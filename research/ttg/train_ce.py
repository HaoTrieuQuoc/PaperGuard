"""Train the TTG cross-encoder: (masked sentence, masked cell) -> "this number is this cell".

Training data (train split only):
  * TTG_written_v1/mentions.jsonl  (written sentences, cell or NONE)
  * TTG_v1/mentions.jsonl          tier strong / strong_disamb (natural, distant-supervised)
Each mention is a list-wise example: the gold candidate + K negatives from the same paper (hard negatives first:
same row, same column, same table, then random) + a NONE candidate. Loss: cross-entropy over the list.

Evaluation (never trained on): natural TTG_v1 mentions of the dev / test / excluded_v2 (Test_Matcher v2 papers)
splits, tiers strong + strong_disamb, ranked against ALL cells of their paper + NONE. Reports Acc@1 / Acc@5 and
a lexical baseline (token overlap) on the same candidates.

  python train_ce.py [--epochs 3] [--k 15] [--model allenai/scibert_scivocab_uncased] [--out runs/ce_v1]
"""
from __future__ import annotations

import argparse
import json
import random
import re
import time
from collections import defaultdict
from pathlib import Path

import torch
from torch import nn
from transformers import AutoModelForSequenceClassification, AutoTokenizer

HERE = Path(__file__).resolve().parent
import os
DS = Path(os.environ.get("TTG_DS", str(HERE.parent / "datasets")))
CELLS = os.environ.get("TTG_CELLS", "cells.jsonl")   # cells_v2.jsonl = richer cell descriptions (build_cells_v2.py)
NONE_TEXT = "NONE | this number is not a value of any table cell"


def load(path):
    return [json.loads(l) for l in open(path, encoding="utf-8")]


def query(m):
    prev = (m.get("prev") or "")[-300:]
    return (prev + " [SEP] " if prev else "") + m["text"]


def build_index(cells):
    by_pid = defaultdict(list)
    for c in cells:
        by_pid[c["pid"]].append(c)
    return by_pid


def negatives(gold, pool, k, rng):
    same_row = [c for c in pool if c["table_id"] == gold["table_id"] and c["row"] == gold["row"] and c is not gold]
    same_col = [c for c in pool if c["table_id"] == gold["table_id"] and c["col"] == gold["col"] and c is not gold]
    same_tab = [c for c in pool if c["table_id"] == gold["table_id"] and c is not gold]
    rest = [c for c in pool if c is not gold]
    out, seen = [], set()
    for group, n in ((same_row, 4), (same_col, 4), (same_tab, 4), (rest, k)):
        rng.shuffle(group)
        for c in group[:n]:
            if c["cell_id"] not in seen and len(out) < k:
                out.append(c)
                seen.add(c["cell_id"])
    return out


def examples(mentions, by_pid, cell_of, k, rng):
    ex = []
    for m in mentions:
        pool = by_pid.get(m["pid"], [])
        if not pool:
            continue
        if m["label"] == "NONE":
            negs = rng.sample(pool, min(k, len(pool)))
            ex.append((query(m), [NONE_TEXT] + [c["text"] for c in negs], 0))
            continue
        gold = cell_of.get(m["label"])
        if gold is None:
            continue
        negs = negatives(gold, pool, k - 1, rng)
        cands = [gold["text"], NONE_TEXT] + [c["text"] for c in negs]
        ex.append((query(m), cands, 0))
    return ex


def lexical(q, cand):
    tok = lambda s: set(re.findall(r"[a-z][a-z0-9\-]+|\d+", s.lower()))
    a, b = tok(q), tok(cand)
    return len(a & b) / (len(b) ** 0.5 + 1e-6)


@torch.no_grad()
def evaluate(model, tok, mentions, by_pid, device, bs=64, max_len=256):
    model.eval()
    res = {"n": 0, "ce@1": 0, "ce@5": 0, "lex@1": 0, "lex@5": 0}
    per = []
    for m in mentions:
        pool = by_pid.get(m["pid"], [])
        if not pool or not any(c["cell_id"] == m["label"] for c in pool):
            continue
        cands = [NONE_TEXT] + [c["text"] for c in pool]
        ids = ["NONE"] + [c["cell_id"] for c in pool]
        q = query(m)
        scores = []
        for i in range(0, len(cands), bs):
            enc = tok([q] * len(cands[i:i + bs]), cands[i:i + bs], truncation="longest_first", max_length=max_len,
                      padding=True, return_tensors="pt").to(device)
            with torch.autocast("cuda", dtype=torch.float16, enabled=device == "cuda"):
                scores += model(**enc).logits[:, 0].float().tolist()
        order = [ids[j] for j in sorted(range(len(ids)), key=lambda j: -scores[j])]
        lex = [ids[j] for j in sorted(range(len(ids)), key=lambda j: -lexical(q, cands[j]))]
        res["n"] += 1
        res["ce@1"] += order[0] == m["label"]
        res["ce@5"] += m["label"] in order[:5]
        res["lex@1"] += lex[0] == m["label"]
        res["lex@5"] += m["label"] in lex[:5]
        per.append({"mention_id": m["mention_id"], "gold": m["label"], "top5": order[:5], "n_cands": len(ids)})
    n = max(res["n"], 1)
    return {k: (round(v / n, 3) if k != "n" else v) for k, v in res.items()}, per


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="allenai/scibert_scivocab_uncased")
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--k", type=int, default=15)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--max_len", type=int, default=192)
    ap.add_argument("--accum", type=int, default=4)
    ap.add_argument("--out", default=str(HERE / "runs" / "ce_v1"))
    ap.add_argument("--no_natural", action="store_true", help="train on written sentences only")
    ap.add_argument("--eval_before", action="store_true")
    a = ap.parse_args()
    rng = random.Random(7)
    torch.manual_seed(7)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    cells = load(DS / "TTG_v1" / CELLS)
    by_pid, cell_of = build_index(cells), {c["cell_id"]: c for c in cells}
    nat = load(DS / "TTG_v1" / "mentions.jsonl")
    wr = load(DS / "TTG_written_v1" / "mentions.jsonl")
    pos_tiers = ("strong", "strong_disamb")
    train_m = [m for m in wr if m["split"] == "train"]
    if not a.no_natural:
        train_m += [m for m in nat if m["split"] == "train" and m["tier"] in pos_tiers]
        none_nat = [m for m in nat if m["split"] == "train" and m["label"] == "NONE"]
        train_m += rng.sample(none_nat, min(len(none_nat), len(train_m) // 5))
    evals = {s: [m for m in nat if m["split"] == s and m["tier"] in pos_tiers] for s in ("dev", "test", "excluded_v2")}
    print({"train_mentions": len(train_m), **{f"eval_{k}": len(v) for k, v in evals.items()}}, flush=True)

    tok = AutoTokenizer.from_pretrained(a.model)
    model = AutoModelForSequenceClassification.from_pretrained(a.model, num_labels=1).to(device)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    before = {k: evaluate(model, tok, v, by_pid, device, max_len=a.max_len)[0] for k, v in evals.items()}         if a.eval_before else {}
    if before:
        print("before training:", before, flush=True)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.01)
    scaler = torch.amp.GradScaler(enabled=device == "cuda")
    loss_fn = nn.CrossEntropyLoss()
    log = {"args": vars(a), "before": before, "epochs": []}
    for ep in range(a.epochs):
        model.train()
        ex = examples(train_m, by_pid, cell_of, a.k, rng)
        rng.shuffle(ex)
        t0, tot = time.time(), 0.0
        for i, (q, cands, gold) in enumerate(ex):
            enc = tok([q] * len(cands), cands, truncation="longest_first", max_length=a.max_len, padding=True,
                      return_tensors="pt").to(device)
            with torch.autocast("cuda", dtype=torch.float16, enabled=device == "cuda"):
                logits = model(**enc).logits[:, 0].float().unsqueeze(0)
            loss = loss_fn(logits, torch.tensor([gold], device=device)) / a.accum
            scaler.scale(loss).backward()
            tot += loss.item() * a.accum
            if (i + 1) % a.accum == 0:
                scaler.unscale_(opt)
                nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(opt)
                scaler.update()
                opt.zero_grad()
            if (i + 1) % 200 == 0:
                print(f"ep{ep} {i + 1}/{len(ex)} loss {tot / (i + 1):.4f} {time.time() - t0:.0f}s", flush=True)
        dev, _ = evaluate(model, tok, evals["dev"], by_pid, device, max_len=a.max_len)
        print(f"epoch {ep}: loss {tot / max(len(ex), 1):.4f} dev {dev}", flush=True)
        log["epochs"].append({"epoch": ep, "loss": tot / max(len(ex), 1), "dev": dev})
    final = {}
    for k, v in evals.items():
        final[k], per = evaluate(model, tok, v, by_pid, device, max_len=a.max_len)
        with open(out / f"pred_{k}.jsonl", "w", encoding="utf-8") as f:
            for p in per:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
    log["final"] = final
    print("final:", final, flush=True)
    json.dump(log, open(out / "log.json", "w", encoding="utf-8"), indent=1)
    model.save_pretrained(out / "model")
    tok.save_pretrained(out / "model")


if __name__ == "__main__":
    main()
