"""TTG cross-encoder v2: cells are ranked WITHOUT a NONE candidate; "no cell" is a separate, calibrated decision.

Changes from train_ce.py (v1):
  1. NONE is no longer a candidate. Loss = list-wise CE over [gold + K negatives] for linked mentions
     + BCE on every candidate logit (gold -> 1, negatives -> 0; for a NONE mention all its cells -> 0).
     At inference the best cell is returned; it is "NONE" when its sigmoid score < threshold. The threshold is
     chosen on DEV only (natural dev positives + natural dev NONE mentions), never on test / Test_Matcher v2.
  2. More hard negatives drawn from the WHOLE paper: same row, same column, same table, other tables (K=31).

Evaluation (natural sentences only):
  * link@1 / link@5: rank of the gold cell among ALL cells of the paper (no NONE involved);
  * end-to-end acc@1 with the dev threshold (predicting NONE counts as wrong for a linked mention);
  * NONE detection on natural NONE mentions of the same split: share correctly answered NONE.

  python train_ce2.py [--epochs 4] [--k 31] [--out runs/ce_v2]
"""
from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

import torch
from torch import nn
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from train_ce import CELLS, DS, HERE, build_index, lexical, load, query


def _key(path):
    return " ".join(str(path[-1]).lower().split()) if path else ""


def negatives(gold, pool, k, rng, hard_xtable=False):
    """k negatives for a gold cell: same row, same column, same table, other tables, then anything.
    hard_xtable: first take up to 6 cells of OTHER tables with the same row or column label as the gold cell (the
    most frequent error of the v1 models: same model / metric reported in another table)."""
    xt = []
    if hard_xtable:
        rk, ck = _key(gold.get("row_path")), _key(gold.get("col_path"))
        xt = [c for c in pool if c["table_id"] != gold["table_id"]
              and ((rk and _key(c.get("row_path")) == rk) or (ck and _key(c.get("col_path")) == ck))]
    groups = ((xt, 6),) * bool(xt) + (
        ([c for c in pool if c["table_id"] == gold["table_id"] and c["row"] == gold["row"]], 6),
        ([c for c in pool if c["table_id"] == gold["table_id"] and c["col"] == gold["col"]], 6),
        ([c for c in pool if c["table_id"] == gold["table_id"]], 8),
        ([c for c in pool if c["table_id"] != gold["table_id"]], 6),
        (pool, k),
    )
    out, seen = [], {gold["cell_id"]}
    for group, n in groups:
        group = group[:]
        rng.shuffle(group)
        taken = 0
        for c in group:
            if taken >= n or len(out) >= k:
                break
            if c["cell_id"] not in seen:
                out.append(c)
                seen.add(c["cell_id"])
                taken += 1
    return out


def examples(mentions, by_pid, cell_of, k, rng, hard_xtable=False):
    ex = []
    for m in mentions:
        pool = by_pid.get(m["pid"], [])
        if len(pool) < 2:
            continue
        if m["label"] == "NONE":
            negs = rng.sample(pool, min(k, len(pool)))
            ex.append((query(m), [c["text"] for c in negs], None, m.get("weight", 1.0)))
            continue
        gold = cell_of.get(m["label"])
        if gold is None:
            continue
        ex.append((query(m), [gold["text"]] + [c["text"] for c in negatives(gold, pool, k, rng, hard_xtable)], 0, m.get("weight", 1.0)))
    return ex


@torch.no_grad()
def score_cells(model, tok, m, pool, device, bs=48, max_len=192):
    q = query(m)
    cands = [c["text"] for c in pool]
    scores = []
    for i in range(0, len(cands), bs):
        enc = tok([q] * len(cands[i:i + bs]), cands[i:i + bs], truncation="longest_first", max_length=max_len,
                  padding=True, return_tensors="pt").to(device)
        with torch.autocast("cuda", dtype=torch.float16, enabled=device == "cuda"):
            scores += model(**enc).logits[:, 0].float().tolist()
    return scores


@torch.no_grad()
def run_split(model, tok, pos, neg, by_pid, device, max_len):
    """[(kind, gold, ranked ids, top score, lexical top)] for linked (pos) and NONE (neg) mentions."""
    model.eval()
    rows = []
    for kind, ms in (("pos", pos), ("none", neg)):
        for m in ms:
            pool = by_pid.get(m["pid"], [])
            if not pool or (kind == "pos" and not any(c["cell_id"] == m["label"] for c in pool)):
                continue
            sc = score_cells(model, tok, m, pool, device, max_len=max_len)
            order = sorted(range(len(pool)), key=lambda j: -sc[j])
            q = query(m)
            lex = sorted(range(len(pool)), key=lambda j: -lexical(q, pool[j]["text"]))
            rows.append({"kind": kind, "mention_id": m["mention_id"], "gold": m["label"],
                         "top5": [pool[j]["cell_id"] for j in order[:5]], "top_score": sc[order[0]],
                         "lex5": [pool[j]["cell_id"] for j in lex[:5]], "n_cands": len(pool)})
    return rows


def metrics(rows, thr):
    pos = [r for r in rows if r["kind"] == "pos"]
    neg = [r for r in rows if r["kind"] == "none"]
    sig = lambda x: 1 / (1 + pow(2.718281828, -x))
    n = max(len(pos), 1)
    out = {"n_pos": len(pos), "n_none": len(neg),
           "link@1": round(sum(r["top5"][0] == r["gold"] for r in pos) / n, 3),
           "link@5": round(sum(r["gold"] in r["top5"] for r in pos) / n, 3),
           "lex@1": round(sum(r["lex5"][0] == r["gold"] for r in pos) / n, 3),
           "lex@5": round(sum(r["gold"] in r["lex5"] for r in pos) / n, 3),
           "e2e@1": round(sum(r["top5"][0] == r["gold"] and sig(r["top_score"]) >= thr for r in pos) / n, 3),
           "pos_called_none": round(sum(sig(r["top_score"]) < thr for r in pos) / n, 3)}
    if neg:
        out["none_recall"] = round(sum(sig(r["top_score"]) < thr for r in neg) / len(neg), 3)
    return out


def pick_threshold(rows):
    """Threshold maximising balanced accuracy (linked kept vs NONE detected) on DEV rows."""
    sig = lambda x: 1 / (1 + pow(2.718281828, -x))
    pos = [sig(r["top_score"]) for r in rows if r["kind"] == "pos"]
    neg = [sig(r["top_score"]) for r in rows if r["kind"] == "none"]
    if not pos or not neg:
        return 0.5
    best, best_t = -1, 0.5
    for t in sorted(set(pos + neg)):
        ba = (sum(p >= t for p in pos) / len(pos) + sum(x < t for x in neg) / len(neg)) / 2
        if ba > best:
            best, best_t = ba, t
    return best_t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="allenai/scibert_scivocab_uncased")
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--k", type=int, default=31)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--max_len", type=int, default=192)
    ap.add_argument("--accum", type=int, default=4)
    ap.add_argument("--bce", type=float, default=0.5)
    ap.add_argument("--none_eval", type=int, default=120, help="natural NONE mentions sampled per split")
    ap.add_argument("--out", default=str(HERE / "runs" / "ce_v2"))
    ap.add_argument("--select_dev", type=int, default=150, help="dev mentions (strong+medium) used to pick the epoch")
    ap.add_argument("--train_file", default=None, help="e.g. datasets/TTG_balanced_v1/train.jsonl (replaces the default mix)")
    ap.add_argument("--use_weight", action="store_true", help="multiply each example loss by its 'weight' field")
    ap.add_argument("--hard_xtable", action="store_true",
                    help="add hard negatives from other tables with the same row/column label")
    ap.add_argument("--select_file", default=None,
                    help="pick the epoch on the linked mentions of this file and, if it has NONE mentions, the NONE "
                         "threshold too (e.g. TTG_balanced_v2/dev_natural.jsonl)")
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
    train_m += [m for m in nat if m["split"] == "train" and m["tier"] in pos_tiers]
    none_nat = [m for m in nat if m["split"] == "train" and m["label"] == "NONE"]
    train_m += rng.sample(none_nat, min(len(none_nat), len(train_m) // 5))
    if a.train_file:
        train_m = load(Path(a.train_file))
    ev_rng = random.Random(11)
    evals = {}
    for s in ("dev", "test", "excluded_v2"):
        neg = [m for m in nat if m["split"] == s and m["label"] == "NONE"]
        evals[s] = ([m for m in nat if m["split"] == s and m["tier"] in pos_tiers],
                    ev_rng.sample(neg, min(a.none_eval, len(neg))))
    dev_sel = [m for m in nat if m["split"] == "dev" and m["tier"] in ("strong", "strong_disamb", "medium")]
    dev_sel = ev_rng.sample(dev_sel, min(a.select_dev, len(dev_sel)))
    sel_none = []
    if a.select_file:
        sel_all = load(Path(a.select_file))
        sel = [m for m in sel_all if m["label"] != "NONE"]
        sel_none = [m for m in sel_all if m["label"] == "NONE"]
        dev_sel = random.Random(5).sample(sel, min(400, len(sel)))
    print({"dev_select": len(dev_sel), "select_file": a.select_file}, flush=True)
    print({"train_mentions": len(train_m), **{f"{k}": (len(p), len(n)) for k, (p, n) in evals.items()}}, flush=True)

    tok = AutoTokenizer.from_pretrained(a.model)
    model = AutoModelForSequenceClassification.from_pretrained(a.model, num_labels=1).to(device)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.01)
    scaler = torch.amp.GradScaler(enabled=device == "cuda")
    ce, bce = nn.CrossEntropyLoss(), nn.BCEWithLogitsLoss()
    log = {"args": vars(a), "epochs": []}
    for ep in range(a.epochs):
        model.train()
        ex = examples(train_m, by_pid, cell_of, a.k, rng, a.hard_xtable)
        rng.shuffle(ex)
        t0, tot = time.time(), 0.0
        for i, (q, cands, gold, w) in enumerate(ex):
            enc = tok([q] * len(cands), cands, truncation="longest_first", max_length=a.max_len, padding=True,
                      return_tensors="pt").to(device)
            with torch.autocast("cuda", dtype=torch.float16, enabled=device == "cuda"):
                logits = model(**enc).logits[:, 0].float()
            target = torch.zeros_like(logits)
            loss = a.bce * bce(logits, target if gold is None else target.index_fill(0, torch.tensor([gold],
                                                                                        device=device), 1.0))
            if gold is not None:
                loss = loss + ce(logits.unsqueeze(0), torch.tensor([gold], device=device))
            if a.use_weight:
                loss = loss * w
            scaler.scale(loss / a.accum).backward()
            tot += loss.item()
            if (i + 1) % a.accum == 0:
                scaler.unscale_(opt)
                nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(opt)
                scaler.update()
                opt.zero_grad()
            if (i + 1) % 400 == 0:
                print(f"ep{ep} {i + 1}/{len(ex)} loss {tot / (i + 1):.4f} {time.time() - t0:.0f}s", flush=True)
        sel = metrics(run_split(model, tok, dev_sel, [], by_pid, device, a.max_len), 0.0)
        print(f"epoch {ep}: loss {tot / max(len(ex), 1):.4f} {time.time() - t0:.0f}s dev-select {sel}", flush=True)
        log["epochs"].append({"epoch": ep, "loss": tot / max(len(ex), 1), "dev_select": sel})
        model.save_pretrained(out / f"ckpt_ep{ep}")
        if sel["link@1"] >= max(e["dev_select"]["link@1"] for e in log["epochs"]):
            model.save_pretrained(out / "model")
            tok.save_pretrained(out / "model")
            log["best_epoch"] = ep
        json.dump(log, open(out / "log.json", "w", encoding="utf-8"), indent=1)
    print("best epoch (dev-select link@1):", log["best_epoch"], flush=True)
    model = AutoModelForSequenceClassification.from_pretrained(out / "model", num_labels=1).to(device)
    rows = {s: run_split(model, tok, p, n, by_pid, device, a.max_len) for s, (p, n) in evals.items()}
    # NONE threshold: on the selection file when it has NONE mentions (dev_natural), else on the natural dev split
    if sel_none:
        rows["select"] = run_split(model, tok, dev_sel, sel_none, by_pid, device, a.max_len)
    thr = pick_threshold(rows["select"] if sel_none else rows["dev"])
    final = {s: metrics(r, thr) for s, r in rows.items()}
    for s, r in rows.items():
        with open(out / f"pred_{s}.jsonl", "w", encoding="utf-8") as f:
            for x in r:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
    log.update(threshold=thr, final=final)
    print("threshold (%s):" % ("select_file" if sel_none else "dev"), round(thr, 4), flush=True)
    print("final:", json.dumps(final, indent=1), flush=True)
    json.dump(log, open(out / "log.json", "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
