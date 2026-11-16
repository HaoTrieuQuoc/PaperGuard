"""Train the LUKE-large VALUE-centric RE + FACT-slot + value-role model.

python -m pg_m2.train_re --config configs/kaggle.yaml --device cuda:1
"""
import os
from functools import partial

import numpy as np
import torch
import torch.nn.functional as F

from .common import base_args, setup, load_resources, load_split, write_json
from .data import ReTrainSet, collate_re, CappedPaperSampler
from .evaluate import (Counter3, gold_relations, pred_relations, eval_re_paper, gold_facts, pred_facts,
                       role_and_slot_stats, summarize_role)
from .modeling import PGReModel, save_model
from .predict import re_score_paper, link_slots, make_entity_records, assemble
from .text_utils import HEAD_TYPES, CORE_RELS
from .tokenization import build_base
from .trainer import fit, log_to, set_seed


def re_loss(model, b, cr):
    logits, role = model(b["input_ids"], b["attention_mask"], b["token_type_ids"], b["ent_pos"], b["ent_mask"],
                         b["ent_tt"], b["pair_feats"], b["cand_types"], b["value_feats"])
    B, H, C1 = logits.shape
    tgt = b["slot_tgt"]
    ce = F.cross_entropy(logits.reshape(-1, C1), tgt.reshape(-1), reduction="none", ignore_index=-100).view(B, H)
    T = len(HEAD_TYPES)
    set_w = torch.tensor([cr["re_loss_weight"]] * T + [cr["fact_loss_weight"]] * T, device=logits.device)
    w = b["slot_w"] * (tgt != -100).float() * set_w
    l_slot = (ce * w).sum() / w.sum().clamp(min=1e-6)
    lp = F.log_softmax(role, -1)
    l_role = -(b["role_tgt"] * lp).sum(-1)
    l_role = (l_role * b["role_w"]).sum() / b["role_w"].sum().clamp(min=1e-6)
    loss = l_slot + cr["role_loss_weight"] * l_role
    return loss, {"slot": l_slot.detach(), "role": l_role.detach()}


def gold_entity_list(p):
    return [{"id": e["id"], "type": e["type"], "start": e["start"], "end": e["end"], "text": e["text"],
             "score": e["score"]} for e in p["entities"]]


def slot_sets(paper, links):
    """FACT-slot links vs teacher fact slots (gold VALUEs), as relation-like triples."""
    pred, gold = set(), set()
    for vid, f in paper["facts"].items():
        for t in HEAD_TYPES:
            s = f["slots"][t]
            if not s["known"]:
                continue
            if s["entity_id"]:
                gold.add((s["entity_id"], vid, t))
            if vid in links and links[vid]["fact"][t][0]:
                pred.add((links[vid]["fact"][t][0], vid, t))
    return pred, gold


def evaluate_gold_entities(papers, raw, thr):
    """raw: {pid: re_score_paper output}. RE / FACT-slot / role metrics with teacher entities."""
    c_re, c_slot = Counter3(), Counter3()
    acc = {"role_pairs": []}
    for t in HEAD_TYPES:
        acc[f"slot_{t}"] = []
    for pid, p in papers.items():
        links = link_slots(raw[pid], thr)
        if p["has_re"]:
            eval_re_paper(c_re, pid, pred_relations(links, "re"), gold_relations(p))
        if p["has_fact"]:
            ps, gs = slot_sets(p, links)
            for t in HEAD_TYPES:
                c_slot.add(pid, t, {x for x in ps if x[2] == t}, {x for x in gs if x[2] == t})
            role_and_slot_stats(p, links, acc)
    out = {"re": c_re.report(n_boot=0), "fact_slots": c_slot.report(n_boot=0),
           "role": summarize_role(acc["role_pairs"]),
           "slot_accuracy": {t: round(float(np.mean(acc[f"slot_{t}"])), 4) if acc[f"slot_{t}"] else None
                             for t in HEAD_TYPES}}
    return out


def tune_re_thresholds(papers, raw, log):
    thr = {f"{hs}:{t}": 0.5 for hs in ("re", "fact") for t in HEAD_TYPES}
    grid = [round(x, 2) for x in np.arange(0.05, 0.951, 0.05)]
    for hs in ("re", "fact"):
        for t in HEAD_TYPES:
            best = (-1, 0.5)
            for g in grid:
                cand = dict(thr)
                cand[f"{hs}:{t}"] = g
                rep = evaluate_gold_entities(papers, raw, cand)
                key = CORE_RELS[t] if hs == "re" else t
                f = rep["re" if hs == "re" else "fact_slots"].get(key, {}).get("f1", 0.0)
                if f > best[0] + 1e-9:
                    best = (f, g)
            thr[f"{hs}:{t}"] = float(best[1])
    log(f"[re] slot thresholds: {thr}")
    return thr


def tune_complete(papers, raw, thr, cfg, dic, ext, log):
    """Pick complete_min_conf so that accepted complete facts reach the target precision on val."""
    target = cfg["fact"]["target_precision_complete"]
    rows = []
    for mc in [round(x, 2) for x in np.arange(0.3, 0.951, 0.05)]:
        t2 = dict(thr)
        t2["complete_min_conf"] = mc
        tp = fp = fn = acc_n = 0
        for pid, p in papers.items():
            if not p["has_fact"]:
                continue
            ents = gold_entity_list(p)
            recs = make_entity_records(p, ents, ext, dic)
            links = link_slots(raw[pid], t2)
            _, facts, _ = assemble(p, recs, links, raw[pid], cfg, t2, dic)
            pr = pred_facts(facts, accepted_only=True)
            gd = gold_facts(p)
            tp += len(pr & gd)
            fp += len(pr - gd)
            fn += len(gd - pr)
            acc_n += len(pr)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rows.append({"complete_min_conf": mc, "precision": round(prec, 4),
                     "coverage_recall": round(tp / (tp + fn), 4) if tp + fn else 0.0, "accepted": acc_n})
    ok = [r for r in rows if r["precision"] >= target and r["accepted"] >= 10]
    choice = ok[0] if ok else max(rows, key=lambda r: (r["precision"], r["accepted"]))
    log(f"[re] complete_min_conf -> {choice} (target precision {target})")
    return float(choice["complete_min_conf"]), rows


def main():
    args = base_args("train RE/FACT").parse_args()
    cfg, deadline = setup(args)
    cr = cfg["re"]
    wd = cfg["paths"]["work_dir"]
    log = log_to(os.path.join(wd, "train_re.log"))
    set_seed(cfg["seed"] + 1)
    dic, ext, tok, wt = load_resources(cfg)
    train = load_split(cfg, "train", need="entities")
    val = load_split(cfg, "val", need="entities")
    train = {k: v for k, v in train.items() if v["has_re"] or v["has_fact"]}
    val = {k: v for k, v in val.items() if v["has_re"] or v["has_fact"]}
    log(f"[re] papers train={len(train)} val={len(val)}")
    device = torch.device(args.device)
    luke = build_base(cr.get("base_model") or cfg["base_model"], tok, grad_ckpt=cr["grad_ckpt"])
    mm = getattr(tok, "max_mention_length", 30) or 30
    wt.set_vocab_size(luke.config.vocab_size)
    model = PGReModel(luke, cr["dropout"]).to(device)
    ds = ReTrainSet(train, wt, cr, dic, ext, max_mention=mm)
    # candidate reachability (upper bound of recall), measured on a sample
    reach = np.array([ds[i]["_reach"] for i in range(0, len(ds), max(1, len(ds) // 400))] or [[0] * 8])
    log(f"[re] VALUE samples: {len(ds)}; supervised-slot share per head (re M,D,Me,S | fact M,D,Me,S): "
        f"{np.round(reach.mean(0), 3).tolist()}")
    log(f"[re] words with special/out-of-vocab pieces mapped to <unk>: {wt.n_fixed} e.g. {wt.fixed_examples[:5]}")
    val_eval = dict(list(val.items())[: cr.get("eval_max_papers", 30)])

    def eval_fn(m):
        raw = {pid: re_score_paper(m, p, gold_entity_list(p), wt, cfg, dic, ext, device, mm)
               for pid, p in val_eval.items()}
        rep = evaluate_gold_entities(val_eval, raw, {})
        m.train()
        parts = [rep["re"].get("_micro", {}).get("f1"), rep["fact_slots"].get("_micro", {}).get("f1")]
        parts = [x for x in parts if x is not None]
        return {"main": float(np.mean(parts)) if parts else 0.0,
                "re_f1": rep["re"].get("_micro", {}).get("f1"),
                "fact_slot_f1": rep["fact_slots"].get("_micro", {}).get("f1"),
                "role_acc": rep["role"].get("accuracy")}

    collate = partial(collate_re, pad_id=wt.pad, max_mention=mm)
    sampler = CappedPaperSampler(ds.items, ds.positive, cr.get("max_values_per_paper", 0), seed=cfg["seed"])
    log(f"[re] sampler: cap {cr.get('max_values_per_paper', 0)} VALUEs/paper/epoch -> {len(sampler)} samples/epoch "
        f"(of {len(ds)})")
    state, hist = fit(model, ds, collate, lambda m, b: re_loss(m, b, cr), eval_fn if val_eval else None, cr,
                      wd, "re", device, deadline, log, num_workers=cfg.get("num_workers_loader", 2),
                      seed=cfg["seed"] + 1, sampler=sampler)
    model.load_state_dict(state)
    model.eval()
    thr = {f"{hs}:{t}": 0.5 for hs in ("re", "fact") for t in HEAD_TYPES}
    thr.update({"complete_min_conf": 0.5, "role_review": 0.6})
    if val:
        raw = {pid: re_score_paper(model, p, gold_entity_list(p), wt, cfg, dic, ext, device, mm)
               for pid, p in val.items()}
        thr.update(tune_re_thresholds(val, raw, log))
        thr["complete_min_conf"], rows = tune_complete(val, raw, thr, cfg, dic, ext, log)
        rep = evaluate_gold_entities(val, raw, thr)
        log(f"[re] val after tuning: re={rep['re'].get('_micro')} fact_slots={rep['fact_slots'].get('_micro')} "
            f"role={rep['role']}")
        write_json({"thresholds": thr, "val_report": rep, "complete_curve": rows, "history": hist},
                   os.path.join(wd, "re_tuning.json"))
    out = os.path.join(cfg["paths"]["output_dir"], "re")
    save_model(model, out, tok, "re", extra={"thresholds": thr, "max_mention_length": mm,
                                             "base_model": cr.get("base_model") or cfg["base_model"], "re_cfg": cr}, dtype=cfg["save_dtype"])
    log(f"[re] saved to {out}")


if __name__ == "__main__":
    main()
