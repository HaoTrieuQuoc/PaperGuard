"""Train the claim ↔ cell linker (cross-encoder, listwise softmax over NULL + candidate cells).

  python train_linker.py <pairs.jsonl> <out_dir> [--base distilbert-base-uncased] [--epochs 3] [--neg 15]

Each training query: [NULL] + its labelled cell + up to --neg other candidates (the full list at evaluation).
Prints dev accuracy per epoch: link queries -> top-1 is the labelled cell; NULL queries -> NULL wins.
"""
import argparse
import json
import random
import time
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

NULL_TEXT = "no table cell"          # = paperguard.consistency.linker.NULL_TEXT


def load(p):
    out = {"train": [], "dev": [], "test": []}
    for l in open(p, encoding="utf-8"):
        r = json.loads(l)
        if "error" in r or not r.get("cands"):
            continue
        out[r["split"]].append(r)
    return out


def group(r, neg, rng):
    """(texts, target indices) with texts[0] = NULL."""
    cands = list(range(len(r["cands"])))
    pos = [k - 1 for k in r.get("labels") or [r["label"]] if k]
    if neg is not None:
        others = [k for k in cands if k not in pos]
        rng.shuffle(others)
        cands = sorted(pos + others[:neg])
    texts = [NULL_TEXT] + [r["cands"][k] for k in cands]
    targets = [0] if not pos else [1 + cands.index(k) for k in pos]
    return texts, targets


def listwise_loss(lg, targets):
    return torch.logsumexp(lg, 0) - torch.logsumexp(lg[targets], 0)


def logits_for(model, tok, query, texts, max_len, device):
    enc = tok([query] * len(texts), texts, truncation="longest_first", max_length=max_len, padding=True,
              return_tensors="pt").to(device)
    return model(**enc).logits[:, 0]


@torch.no_grad()
def evaluate(model, tok, rows, max_len, device, limit=None):
    model.eval()
    link_ok = link_n = null_ok = null_n = cell_ok = 0
    probs = []
    for r in rows[:limit] if limit else rows:
        texts, tgts = group(r, None, None)
        tgt = tgts[0]
        with torch.autocast("cuda", dtype=torch.float16, enabled=device == "cuda"):
            lg = torch.cat([logits_for(model, tok, r["query"], texts[k:k + 64], max_len, device)
                            for k in range(0, len(texts), 64)]).float()
        p = torch.softmax(lg, 0)
        top = int(p.argmax())
        if tgt == 0:
            null_n += 1
            null_ok += top == 0
        else:
            link_n += 1
            link_ok += top in tgts
            cell_ok += (1 + int(p[1:].argmax())) in tgts       # best cell, NULL left out
        probs.append((tgt, top, float(p[top]), float(p[0])))
    model.train()
    return {"link_acc": link_ok / max(1, link_n), "cell_acc": cell_ok / max(1, link_n),
            "null_acc": null_ok / max(1, null_n), "n_link": link_n,
            "n_null": null_n}, probs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pairs")
    ap.add_argument("out")
    ap.add_argument("--base", default="distilbert-base-uncased")
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--neg", type=int, default=15)
    ap.add_argument("--bq", type=int, default=4, help="queries per step")
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--max-len", type=int, default=192)
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--null-ratio", type=float, default=0.4, help="NULL training queries per real link query")
    ap.add_argument("--tpl-frac", type=float, default=1.0, help="share of template queries kept for training (0 = real only)")
    ap.add_argument("--dev-frac", type=float, default=0.0, help="re-split train+dev by paper with this dev share (0 = keep)")
    ap.add_argument("--grad-ckpt", action="store_true")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    torch.manual_seed(a.seed)
    data = load(a.pairs)
    import zlib
    if a.dev_frac:
        pool = data["train"] + data["dev"]
        is_dev = lambda r: zlib.crc32(r["paper"].encode()) % 1000 < a.dev_frac * 1000
        data["dev"] = [r for r in pool if is_dev(r)]
        data["train"] = [r for r in pool if not is_dev(r)]
    if a.tpl_frac < 1.0:
        data["train"] = [r for r in data["train"] if not r.get("synthetic") or rng.random() < a.tpl_frac]
    real_links = sum(1 for r in data["train"] if r["label"] and not r.get("synthetic"))
    nulls = [r for r in data["train"] if r["label"] == 0]
    rng.shuffle(nulls)
    keep = set(map(id, nulls[:int(a.null_ratio * real_links)]))
    data["train"] = [r for r in data["train"] if r["label"] != 0 or id(r) in keep]
    print({k: (len(v), sum(1 for r in v if r["label"] == 0)) for k, v in data.items()}, "(queries, of which NULL)", flush=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(a.base)
    model = AutoModelForSequenceClassification.from_pretrained(a.base, num_labels=1).to(device)
    if a.grad_ckpt:
        model.gradient_checkpointing_enable()
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.01)
    steps = a.epochs * (len(data["train"]) // a.bq + 1)
    sch = get_linear_schedule_with_warmup(opt, int(0.06 * steps), steps)
    scaler = torch.cuda.amp.GradScaler(enabled=device == "cuda")
    best = -1
    out = Path(a.out)
    for ep in range(a.epochs):
        rows = data["train"][:]
        rng.shuffle(rows)
        t0, tot = time.time(), 0.0
        for k in range(0, len(rows), a.bq):
            loss = 0.0
            with torch.autocast("cuda", dtype=torch.float16, enabled=device == "cuda"):
                for r in rows[k:k + a.bq]:
                    texts, tgts = group(r, a.neg, rng)
                    lg = logits_for(model, tok, r["query"], texts, a.max_len, device).float()
                    loss = loss + listwise_loss(lg, tgts)
                loss = loss / len(rows[k:k + a.bq])
            opt.zero_grad()
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(opt)
            scaler.update()
            sch.step()
            tot += float(loss.detach())
            step = k // a.bq + 1
            if step % 200 == 0:
                print(f"ep {ep} step {step}/{len(rows) // a.bq} loss {tot / 200:.4f} {time.time() - t0:.0f}s", flush=True)
                tot = 0.0
        m, _ = evaluate(model, tok, [r for r in data["dev"] if not r.get("synthetic")], a.max_len, device)
        ms, _ = evaluate(model, tok, [r for r in data["dev"] if r.get("synthetic")], a.max_len, device, limit=100)
        print(f"== epoch {ep} dev real {m} | dev templates {ms}", flush=True)
        score = m["cell_acc"] + 0.5 * m["null_acc"]
        if score > best:
            best = score
            out.mkdir(parents=True, exist_ok=True)
            model.save_pretrained(out)
            tok.save_pretrained(out)
            json.dump({"max_len": a.max_len, "base": a.base, "dev": m, "epoch": ep},
                      open(out / "linker_config.json", "w"), indent=1)
    model = AutoModelForSequenceClassification.from_pretrained(out).to(device)
    for split in ("dev", "test"):
        m, probs = evaluate(model, tok, [r for r in data[split] if not r.get("synthetic")], a.max_len, device)
        print(f"== best model on {split}: {m}", flush=True)
        json.dump(probs, open(out / f"probs_{split}.json", "w"))


if __name__ == "__main__":
    main()
