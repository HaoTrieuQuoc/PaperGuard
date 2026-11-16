"""Shared fine-tuning loop: LLRD AdamW, warmup+linear decay, fp16 AMP, grad accumulation,
gradient checkpointing, time-budget aware epoch planning, resumable checkpoints."""
import json
import math
import os
import random
import time

import numpy as np
import torch
from torch.utils.data import DataLoader


def set_seed(s):
    random.seed(s)
    np.random.seed(s)
    torch.manual_seed(s)
    torch.cuda.manual_seed_all(s)


def log_to(path):
    def _log(msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    return _log


def param_groups(model, lr_enc, lr_head, llrd, wd):
    luke = model.luke
    layers = luke.encoder.layer
    n = len(layers)
    groups, seen = [], set()

    def add(params, lr):
        dec, nodec = [], []
        for name, p in params:
            if not p.requires_grad or id(p) in seen:
                continue
            seen.add(id(p))
            (nodec if (p.ndim == 1 or "LayerNorm" in name or "bias" in name) else dec).append(p)
        if dec:
            groups.append({"params": dec, "lr": lr, "weight_decay": wd})
        if nodec:
            groups.append({"params": nodec, "lr": lr, "weight_decay": 0.0})

    # new token-type rows must move fast
    add([("tt", luke.embeddings.token_type_embeddings.weight),
         ("ett", luke.entity_embeddings.token_type_embeddings.weight)], lr_head * 0.5)
    for i, layer in enumerate(layers):
        add(list(layer.named_parameters()), lr_enc * (llrd ** (n - 1 - i)))
    add(list(luke.embeddings.named_parameters()) + list(luke.entity_embeddings.named_parameters()),
        lr_enc * (llrd ** n))
    add(list(luke.named_parameters()), lr_enc)
    add([(n_, p) for n_, p in model.named_parameters() if not n_.startswith("luke.")], lr_head)
    for g in groups:
        g["base_lr"] = g["lr"]
    return groups


class Plan:
    """Mutable schedule so the number of epochs can be cut to fit the time budget."""

    def __init__(self, steps_per_epoch, epochs, warmup_ratio):
        self.spe, self.epochs, self.wr = steps_per_epoch, epochs, warmup_ratio

    @property
    def total(self):
        return max(1, self.spe * self.epochs)

    def factor(self, step):
        warm = max(1, int(self.wr * self.total))
        if step < warm:
            return (step + 1) / warm
        return max(0.0, (self.total - step) / max(1, self.total - warm))


def fit(model, train_ds, collate, loss_fn, eval_fn, tcfg, work_dir, tag, device, deadline, log,
        num_workers=2, seed=42, sampler=None):
    """Returns (best_state_dict_on_cpu, history)."""
    set_seed(seed)
    os.makedirs(work_dir, exist_ok=True)
    dl = DataLoader(train_ds, batch_size=tcfg["batch_size"], shuffle=sampler is None, sampler=sampler,
                    num_workers=num_workers,
                    collate_fn=collate, drop_last=False, persistent_workers=num_workers > 0,
                    pin_memory=str(device).startswith("cuda"))
    accum = max(1, tcfg["grad_accum"])
    spe = math.ceil(len(dl) / accum)
    plan = Plan(spe, tcfg["epochs"], tcfg["warmup_ratio"])
    groups = param_groups(model, tcfg["lr_encoder"], tcfg["lr_head"], tcfg["llrd"], tcfg["weight_decay"])
    opt = torch.optim.AdamW(groups, lr=tcfg["lr_encoder"], betas=(0.9, 0.98), eps=1e-6)
    use_amp = bool(tcfg.get("fp16")) and str(device).startswith("cuda")
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)
    ckpt = os.path.join(work_dir, f"{tag}_resume.pt")
    best_path = os.path.join(work_dir, f"{tag}_best.pt")
    start_epoch, step, best, history = 0, 0, -1.0, []
    loss_curve = []
    if os.path.exists(ckpt):
        st = torch.load(ckpt, map_location="cpu", weights_only=False)
        model.load_state_dict(st["model"])
        opt.load_state_dict(st["opt"])
        scaler.load_state_dict(st["scaler"])
        start_epoch, step, best, history = st["epoch"] + 1, st["step"], st["best"], st["history"]
        loss_curve = st.get("loss_curve", [])
        plan.epochs = st.get("epochs", plan.epochs)
        log(f"[{tag}] resumed from epoch {start_epoch}")
    log(f"[{tag}] train items={len(train_ds)} batches/epoch={len(dl)} opt-steps/epoch={spe} epochs={plan.epochs}")
    model.train()
    t_epoch0 = time.time()
    planned = start_epoch > 0
    eval_reserve = tcfg.get("eval_reserve_min", 20) * 60
    for epoch in range(start_epoch, 1000):
        if epoch >= plan.epochs:
            break
        model.train()
        if sampler is not None and hasattr(sampler, "set_epoch"):
            sampler.set_epoch(epoch)
        t0 = time.time()
        run_loss, n_loss = 0.0, 0
        opt.zero_grad(set_to_none=True)
        for it, batch in enumerate(dl):
            batch = {k: v.to(device, non_blocking=True) for k, v in batch.items()}
            with torch.autocast("cuda", dtype=torch.float16, enabled=use_amp):
                loss, parts = loss_fn(model, batch)
            scaler.scale(loss / accum).backward()
            run_loss += float(loss.detach())
            n_loss += 1
            if (it + 1) % accum == 0 or it + 1 == len(dl):
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                f = plan.factor(step)
                for g in opt.param_groups:
                    g["lr"] = g["base_lr"] * f
                scaler.step(opt)
                scaler.update()
                opt.zero_grad(set_to_none=True)
                step += 1
                if step % 50 == 0:
                    loss_curve.append({"step": step, "epoch": epoch, "loss": round(run_loss / max(1, n_loss), 5),
                                       **{k: round(float(v), 5) for k, v in parts.items()}})
                    log(f"[{tag}] ep{epoch} step {step}/{plan.total} loss {run_loss / max(1, n_loss):.4f} "
                        f"{ {k: round(float(v), 4) for k, v in parts.items()} }")
                    run_loss, n_loss = 0.0, 0
                # time-budget planning after 40 optimizer steps of the first epoch
                if not planned and step == min(40, spe):
                    sec_step = (time.time() - t0) / step
                    ep_time = sec_step * spe * 1.08 + tcfg.get("eval_minutes_est", 6) * 60
                    remaining = deadline - time.time() - eval_reserve
                    fit_ep = max(1, int(remaining // ep_time))
                    if fit_ep < plan.epochs:
                        log(f"[{tag}] time budget: {ep_time / 60:.1f} min/epoch, cutting epochs "
                            f"{plan.epochs} -> {fit_ep} (schedule rescaled)")
                        plan.epochs = fit_ep
                    else:
                        log(f"[{tag}] time budget OK: ~{ep_time / 60:.1f} min/epoch x {plan.epochs}")
                    planned = True
            if time.time() > deadline - eval_reserve:
                log(f"[{tag}] deadline reached inside epoch {epoch}; stopping")
                break
        model.eval()
        score = eval_fn(model) if eval_fn else {"main": -float(epoch)}
        score["epoch"] = epoch
        score["minutes"] = round((time.time() - t0) / 60, 1)
        history.append(score)
        log(f"[{tag}] epoch {epoch} eval {json.dumps(score)}")
        if score["main"] > best:
            best = score["main"]
            torch.save({k: v.detach().cpu() for k, v in model.state_dict().items()}, best_path)
            log(f"[{tag}] new best {best:.4f} saved")
        if tcfg.get("save_resume", True) and epoch + 1 < plan.epochs:
            torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "scaler": scaler.state_dict(),
                        "epoch": epoch, "step": step, "best": best, "history": history, "epochs": plan.epochs,
                        "loss_curve": loss_curve}, ckpt)
        if time.time() > deadline - eval_reserve:
            break
    if os.path.exists(ckpt):
        os.remove(ckpt)
    state = torch.load(best_path, map_location="cpu") if os.path.exists(best_path) else model.state_dict()
    with open(os.path.join(work_dir, f"{tag}_history.json"), "w") as f:
        json.dump({"epochs": history, "loss_curve": loss_curve, "steps_per_epoch": spe,
                   "planned_epochs": plan.epochs}, f, indent=1)
    log(f"[{tag}] done in {(time.time() - t_epoch0) / 60:.1f} min; best main={best:.4f}")
    return state, history
