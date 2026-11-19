"""B. Table ranker: (masked sentence, table summary) -> "this number is reported in this table".

Each table of a paper is summarised (value-blind) as
  "<Table N> | caption: ... | columns: c1; c2; ... | rows: r1; r2; ..."
built from TTG_v1 cells. The gold table of a linked mention is the table of its gold cell. Loss, as in
train_ce2: list-wise CE over all tables of the paper + 0.5 * BCE (NONE mentions: every table -> 0).
The epoch is picked on table@1 of the linked mentions of --select_file (dev_written). Then the model is
combined with the cell ranker by eval_combo.py:  score(cell) = cell_logit + alpha * log_softmax(table)[table].

  python train_table.py --train_file ../datasets/TTG_balanced_v1/train.jsonl \
      --select_file ../datasets/TTG_balanced_v1/dev_written.jsonl --epochs 4 --out runs/table_v1
"""
from __future__ import annotations

import argparse
import json
import random
import time
from collections import defaultdict
from pathlib import Path

import torch
from torch import nn
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from train_ce import CELLS, DS, load, query


def table_texts(cells):
    """{pid: [(table_id, text)]}"""
    by_t = defaultdict(list)
    for c in cells:
        by_t[(c["pid"], c["table_id"])].append(c)
    out = defaultdict(list)
    for (pid, tid), cs in by_t.items():
        t = cs[0]["text"]
        cap = t.split("caption: ")[-1][:160] if "caption: " in t else ""
        cols, rows, seen_c, seen_r = [], [], set(), set()
        for c in sorted(cs, key=lambda c: (c["row"], c["col"])):
            cl = " › ".join(p for p in c["col_path"] if p.strip())[:30]
            rl = " › ".join(p for p in c["row_path"] if p.strip())[:30]
            if cl and cl not in seen_c:
                seen_c.add(cl)
                cols.append(cl)
            if rl and rl not in seen_r:
                seen_r.add(rl)
                rows.append(rl)
        out[pid].append((tid, f"{cs[0]['table_label']} | caption: {cap} | columns: {'; '.join(cols[:10])}"
                              f" | rows: {'; '.join(rows[:12])}"))
    return out


def table_of(label):
    return label.split("#", 1)[1].split(":")[0]


@torch.no_grad()
def score_tables(model, tok, m, tabs, device, max_len=256):
    q = query(m)
    enc = tok([q] * len(tabs), [t for _, t in tabs], truncation="longest_first", max_length=max_len,
              padding=True, return_tensors="pt").to(device)
    with torch.autocast("cuda", dtype=torch.float16, enabled=device == "cuda"):
        return model(**enc).logits[:, 0].float().tolist()


def table_at1(model, tok, ms, tt, device, max_len):
    model.eval()
    ok = n = 0
    for m in ms:
        tabs = tt.get(m["pid"], [])
        if len(tabs) < 2:
            continue
        sc = score_tables(model, tok, m, tabs, device, max_len)
        n += 1
        ok += tabs[max(range(len(tabs)), key=lambda j: sc[j])][0] == table_of(m["label"])
    return round(ok / max(n, 1), 3), n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="allenai/scibert_scivocab_uncased")
    ap.add_argument("--train_file", required=True)
    ap.add_argument("--select_file", required=True)
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--max_len", type=int, default=256)
    ap.add_argument("--accum", type=int, default=4)
    ap.add_argument("--bce", type=float, default=0.5)
    ap.add_argument("--max_tables", type=int, default=16)
    ap.add_argument("--out", default="runs/table_v1")
    a = ap.parse_args()
    rng = random.Random(7)
    torch.manual_seed(7)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tt = table_texts(load(DS / "TTG_v1" / CELLS))
    train = [m for m in load(Path(a.train_file)) if len(tt.get(m["pid"], [])) >= 2]
    sel = [m for m in load(Path(a.select_file)) if m["label"] != "NONE" and len(tt.get(m["pid"], [])) >= 2]
    print({"train": len(train), "select": len(sel)}, flush=True)
    tok = AutoTokenizer.from_pretrained(a.model)
    model = AutoModelForSequenceClassification.from_pretrained(a.model, num_labels=1).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.01)
    scaler = torch.amp.GradScaler(enabled=device == "cuda")
    ce, bce = nn.CrossEntropyLoss(), nn.BCEWithLogitsLoss()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    log = {"args": vars(a), "epochs": []}
    best = -1
    for ep in range(a.epochs):
        model.train()
        rng.shuffle(train)
        t0, tot = time.time(), 0.0
        for i, m in enumerate(train):
            tabs = tt[m["pid"]]
            gold = None
            if m["label"] != "NONE":
                g = table_of(m["label"])
                gold_t = [t for t in tabs if t[0] == g]
                if not gold_t:
                    continue
                rest = [t for t in tabs if t[0] != g]
                rng.shuffle(rest)
                tabs = gold_t + rest[:a.max_tables - 1]
                gold = 0
            else:
                tabs = rng.sample(tabs, min(len(tabs), a.max_tables))
            enc = tok([query(m)] * len(tabs), [t for _, t in tabs], truncation="longest_first",
                      max_length=a.max_len, padding=True, return_tensors="pt").to(device)
            with torch.autocast("cuda", dtype=torch.float16, enabled=device == "cuda"):
                logits = model(**enc).logits[:, 0].float()
            target = torch.zeros_like(logits)
            if gold is not None:
                target[gold] = 1.0
            loss = a.bce * bce(logits, target)
            if gold is not None:
                loss = loss + ce(logits.unsqueeze(0), torch.tensor([gold], device=device))
            loss = loss * m.get("weight", 1.0)
            scaler.scale(loss / a.accum).backward()
            tot += loss.item()
            if (i + 1) % a.accum == 0:
                scaler.unscale_(opt)
                nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(opt)
                scaler.update()
                opt.zero_grad()
            if (i + 1) % 1000 == 0:
                print(f"ep{ep} {i + 1}/{len(train)} loss {tot / (i + 1):.4f} {time.time() - t0:.0f}s", flush=True)
        acc, n = table_at1(model, tok, sel, tt, device, a.max_len)
        print(f"epoch {ep}: loss {tot / max(len(train), 1):.4f} table@1 on select {acc} (n={n}) {time.time() - t0:.0f}s",
              flush=True)
        log["epochs"].append({"epoch": ep, "loss": tot / max(len(train), 1), "select_table@1": acc})
        if acc > best:
            best = acc
            model.save_pretrained(out / "model")
            tok.save_pretrained(out / "model")
            log["best_epoch"] = ep
        json.dump(log, open(out / "log.json", "w", encoding="utf-8"), indent=1)
    print("best epoch:", log["best_epoch"], "table@1", best, flush=True)


if __name__ == "__main__":
    main()
