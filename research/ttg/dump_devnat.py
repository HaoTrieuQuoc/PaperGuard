"""Natural mentions to be checked by hand: the dev_natural set (--pool dev) and extra training labels (--pool train).

Why: the natural dev split of TTG_v1 has 17 linked mentions, so epochs, the table-ranker weight and the decision rules
were chosen on hand-written sentences (dev_written) and did not transfer to natural text. TTG_v1 train papers have
only ~370 natural strong / medium mentions in total, so natural labels have to be checked by hand.

--pool dev: train-split papers WITHOUT hand-written data (no written training data is lost), selected by
sha1(pid:dev_n) % 100 < DEV_NAT_PCT. All their mentions leave training (build_balanced.py --version v2).
Candidates: every natural mention labelled strong / strong_disamb / medium / weak / AMBIG.
Output: ../datasets/TTG_devnat_v1/{papers.txt, candidates.jsonl}.

--pool train: the remaining train papers (not dev_natural, not dev_written). Candidates: medium, weak, and AMBIG whose
value has a decimal point or a % (integer AMBIG values are almost always settings, counts or section numbers).
Output: ../datasets/TTG_natlab_v1/{papers.txt, candidates.jsonl}.

--pool test: every test-split paper, with the same candidates as --pool dev, so the test labels follow the same judging
rules as dev_natural. Output: ../datasets/TTG_testnat_v1/{papers.txt, candidates.jsonl}.

Each candidate lists every cell of the paper whose value agrees with the stated number (num_agree). NONE mentions keep
the automatic label (39/40 correct in human_review_v2). The checked labels go to labels.jsonl next to candidates.jsonl:
{"mention_id", "label": cell_id | "NONE" | "skip", "note", "checked_by"}.

  python dump_devnat.py [--pool dev|train|test]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.environ.get("PG_SRC", str(HERE.parents[1] / "platform" / "backend" / "src")))
from paperguard.consistency.anchor import num_agree  # noqa: E402
from paperguard.consistency.numbers import parse_number  # noqa: E402

DS = HERE.parent / "datasets"
DEV_NAT_PCT = 60        # the first 84 papers were selected with 30 (a subset: same hash)
CHECK = ("strong", "strong_disamb", "medium", "weak", "AMBIG")


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def devnat_papers(nat, written_pids):
    pids = sorted({m["pid"] for m in nat if m["split"] == "train" and m["pid"] not in written_pids})
    return [p for p in pids if int(hashlib.sha1(f"{p}:dev_n".encode()).hexdigest(), 16) % 100 < DEV_NAT_PCT]


def dev_written_papers(written_pids):
    return {p for p in written_pids if int(hashlib.sha1(f"{p}:dev_w".encode()).hexdigest(), 16) % 100 < 10}


def wanted(m, pool):
    kind = m["tier"] or m["label"]
    if pool in ("dev", "test"):
        return kind in CHECK
    if kind == "AMBIG":
        return "." in m["value_text"] or "%" in m["value_text"]
    return kind in ("medium", "weak")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", choices=("dev", "train", "test"), default="dev")
    pool = ap.parse_args().pool
    nat = load(DS / "TTG_v1" / "mentions.jsonl")
    written = {m["pid"] for m in load(DS / "TTG_written_v1" / "mentions.jsonl")}
    dev = set(devnat_papers(nat, written))
    if pool == "dev":
        papers, out_dir = dev, DS / "TTG_devnat_v1"
    elif pool == "test":
        papers, out_dir = {m["pid"] for m in nat if m["split"] == "test"}, DS / "TTG_testnat_v1"
    else:
        papers = {m["pid"] for m in nat if m["split"] == "train"} - dev - dev_written_papers(written)
        out_dir = DS / "TTG_natlab_v1"
    cells = defaultdict(list)
    for c in load(DS / "TTG_v1" / "cells.jsonl"):
        if c["pid"] in papers:
            c["_n"] = parse_number(c["value_text"])
            cells[c["pid"]].append(c)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "papers.txt").write_text("\n".join(sorted(papers)) + "\n", encoding="utf-8")
    rows = []
    for m in nat:
        if m["pid"] not in papers or not wanted(m, pool):
            continue
        kind = m["tier"] or m["label"]
        n = parse_number(m["value_text"])
        eq = [c["cell_id"] for c in cells[m["pid"]] if n is not None and c["_n"] is not None and num_agree(n, c["_n"])]
        rows.append({"mention_id": m["mention_id"], "pid": m["pid"], "auto": kind,
                     "auto_label": m["label"] if kind != "AMBIG" else None, "value_text": m["value_text"],
                     "text": m["text"], "prev": m["prev"], "equal_cells": eq})
    with open(out_dir / "candidates.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print({"pool": pool, "papers": len(papers), "candidates": len(rows),
           "by_auto": {k: sum(r["auto"] == k for r in rows) for k in CHECK},
           "no_equal_cell": sum(not r["equal_cells"] for r in rows)})


if __name__ == "__main__":
    main()
