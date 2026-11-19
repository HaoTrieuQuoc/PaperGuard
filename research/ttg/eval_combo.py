"""B + C evaluation: cell ranker (+ optional table ranker) + value-aware decision, on fixed natural eval sets.

Step 1 (score, cached): for every mention of dev_natural, dev_written and the eval_* sets the cell model scores all
cells of the paper and the table model scores all tables. Cached to <out>/scores_<set>.json.
Step 2 (B): combined score = cell_logit + alpha * log_softmax(table_logits)[table of the cell]. alpha is chosen on
the tuning set (link@1), never on the eval sets.
Step 3 (C): value-aware decision on the combined top-K (as value_check / tune_flags):
  SUPPORTED     a cell in the top-K agrees with the stated value;
  CONTRADICTION a compatible cell in the top max_rank, within max_margin of the best score, looks like a misprint;
  REVIEW        (optional) same decimals and <= 10% apart;
  UNLINKED      otherwise.
  then the value-elsewhere rule (value_check.elsewhere, mode off / table / paper): a flag is dropped (or, mode
  "table", downgraded to REVIEW when the equal cell is in another table) if the stated value is printed in a cell.
  Scenarios: A = consistent value (false flags), B = injected misprint (caught on the gold cell), C = NONE numbers
  (false alarms). (max_rank, max_margin, allow_review, elsewhere) are tuned on the tuning set only:
  maximise B subject to A <= 5% and C <= 3%.
Tuning set (--tune): "natural" = dev_natural.jsonl of TTG_balanced_v2 (hand-checked natural mentions of held-out
train papers + the TTG_v1 natural dev split); "written" = dev_written + natural dev (the TTG_balanced_v1 setting).
Dataset: TTG_BAL=TTG_balanced_v2 (default TTG_balanced_v1).
Step 4: if research/datasets/TTG_v1/human_review_v2.csv has verdicts, the same metrics on the human-verified subset.

  python eval_combo.py --cell_model runs/ce_balanced_10ep/model [--table_model runs/table_v1/model] --out runs/combo_x
  (set TTG_CELLS=cells_v2.jsonl when the cell model was trained on cells_v2)
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import os
import math
import random
import sys
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.environ.get("PG_SRC", str(HERE.parents[1] / "platform" / "backend" / "src")))
from paperguard.consistency.anchor import num_agree  # noqa: E402
from paperguard.consistency.numbers import near_miss, parse_number  # noqa: E402

from train_ce import CELLS, DS, build_index, load  # noqa: E402
from train_ce2 import score_cells  # noqa: E402
from train_table import score_tables, table_texts  # noqa: E402
from value_check import ELSEWHERE_MODES, REL_REVIEW, compatible, elsewhere, factor, misprint, perturb  # noqa: E402

BAL = DS / os.environ.get("TTG_BAL", "TTG_balanced_v1")
SETS = (["dev_natural"] if (BAL / "dev_natural.jsonl").exists() else []) + [
    "dev_written", "eval_dev_strong", "eval_dev_none", "eval_test_strong", "eval_test_medium", "eval_test_none",
    "eval_excluded_v2_strong", "eval_excluded_v2_medium", "eval_excluded_v2_none"] + (
    ["test_natural"] if (BAL / "test_natural.jsonl").exists() else [])   # hand-checked test; never used for tuning


def score_all(a, by_pid, tt, out):
    if all((out / f"scores_{s}.json").exists() for s in SETS):
        return                                   # cached: evaluation only, no model is loaded
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(a.cell_model)
    cm = AutoModelForSequenceClassification.from_pretrained(a.cell_model, num_labels=1).to(device).eval()
    tm = ttok = None
    if a.table_model:
        ttok = AutoTokenizer.from_pretrained(a.table_model)
        tm = AutoModelForSequenceClassification.from_pretrained(a.table_model, num_labels=1).to(device).eval()
    for s in SETS:
        f = out / f"scores_{s}.json"
        if f.exists():
            continue
        rows = []
        ms = load(BAL / f"{s}.jsonl")
        if s == "dev_written":
            ms = random.Random(3).sample(ms, min(len(ms), 500))
        for m in ms:
            pool = by_pid.get(m["pid"], [])
            if not pool or (m["label"] != "NONE" and not any(c["cell_id"] == m["label"] for c in pool)):
                continue
            sc = score_cells(cm, tok, m, pool, device, max_len=a.max_len)
            tabs = tt.get(m["pid"], [])
            ts = score_tables(tm, ttok, m, tabs, device) if tm is not None and len(tabs) > 1 else [0.0] * len(tabs)
            rows.append({"mention_id": m["mention_id"], "pid": m["pid"], "label": m["label"], "value": m["value_text"],
                         "cells": [c["cell_id"] for c in pool], "cell_scores": [round(x, 4) for x in sc],
                         "tables": [t for t, _ in tabs], "table_scores": [round(x, 4) for x in ts]})
        json.dump(rows, open(f, "w", encoding="utf-8"))
        print("scored", s, len(rows), flush=True)


def combined_scores(r, alpha):
    """cell_logit + alpha * log_softmax(table_logits)[table of the cell], in the order of r["cells"]."""
    ts = r["table_scores"]
    mx = max(ts) if ts else 0.0
    lse = mx + math.log(sum(math.exp(x - mx) for x in ts)) if ts else 0.0
    tlp = {t: s - lse for t, s in zip(r["tables"], ts)}
    return [s + alpha * tlp.get(cid.split("#", 1)[1].split(":")[0], 0.0) for cid, s in zip(r["cells"], r["cell_scores"])]


def combined(r, alpha):
    sc = combined_scores(r, alpha)
    order = sorted(range(len(sc)), key=lambda j: -sc[j])
    return [r["cells"][j] for j in order], [sc[j] for j in order]


def link_metrics(rows, alpha):
    pos = [r for r in rows if r["label"] != "NONE"]
    at1 = at5 = tab1 = 0
    for r in pos:
        ids, _ = combined(r, alpha)
        at1 += ids[0] == r["label"]
        at5 += r["label"] in ids[:5]
        tab1 += ids[0].split(":")[0] == r["label"].split(":")[0]
    n = max(len(pos), 1)
    return {"n": len(pos), "link@1": round(at1 / n, 3), "link@5": round(at5 / n, 3), "table@1": round(tab1 / n, 3)}


def decide(n, ids, scores, cnum, p, k=5, pool=None):
    max_rank, max_margin, allow_review = p[:3]
    mode = p[3] if len(p) > 3 else "off"
    one_digit = p[4] if len(p) > 4 else False
    d, cid = _decide(n, ids, scores, cnum, max_rank, max_margin, allow_review, k, one_digit)
    return elsewhere(n, d, cid, pool, cnum, mode)


def _decide(n, ids, scores, cnum, max_rank, max_margin, allow_review, k, one_digit=False):
    for cid in ids[:k]:
        c = cnum.get(cid)
        if c is not None and n is not None and num_agree(n, c):
            return "SUPPORTED", cid
    comp = [(r, cid) for r, cid in enumerate(ids[:k]) if compatible(n, cnum.get(cid))]
    ok = lambda r: r < max_rank and scores[0] - scores[r] <= max_margin
    for r, cid in comp:
        c = cnum[cid]
        if ok(r) and misprint(n, c, *factor(n, c), one_digit=one_digit):
            return "CONTRADICTION", cid
    if allow_review:
        for r, cid in comp:
            c = cnum[cid]
            fa, fc = factor(n, c)
            if ok(r) and n.decimals == c.decimals and c.value and \
                    abs(n.value * fa - c.value * fc) / abs(c.value * fc) <= REL_REVIEW:
                return "REVIEW", cid
    return "UNLINKED", None


def value_metrics(rows, cnum, alpha, p):
    rng = random.Random(5)
    a = an = b = bn = bw = c = cn = sup_gold = 0
    for r in rows:
        ids, sc = combined(r, alpha)
        n = parse_number(r["value"])
        if n is None:
            continue
        if r["label"] == "NONE":
            cn += 1
            c += decide(n, ids, sc, cnum, p, pool=r["cells"])[0] in ("CONTRADICTION", "REVIEW")
            continue
        an += 1
        d, cid = decide(n, ids, sc, cnum, p, pool=r["cells"])
        a += d in ("CONTRADICTION", "REVIEW")
        sup_gold += d == "SUPPORTED" and cid == r["label"]
        pert = perturb(r["value"], rng)
        if pert:
            bn += 1
            d2, cid2 = decide(parse_number(pert[1]), ids, sc, cnum, p, pool=r["cells"])
            if d2 in ("CONTRADICTION", "REVIEW"):
                b += cid2 == r["label"]
                bw += cid2 != r["label"]
    f = lambda x, y: round(x / max(y, 1), 3)
    return {"A_supported_on_gold": f(sup_gold, an), "A_false_flag": f(a, an), "B_caught_gold": f(b, bn),
            "B_flag_wrong_cell": f(bw, bn), "C_false_alarm": f(c, cn), "n": [an, bn, cn]}


def human_rows(rows_by_id):
    p = DS / "TTG_v1" / "human_review_v2.csv"
    if not p.exists():
        return []
    out = []
    for h in csv.DictReader(open(p, encoding="utf-8-sig")):
        v = (h.get("verdict") or "").strip().lower()
        r = rows_by_id.get(h["mention_id"])
        if not v or v == "skip" or r is None:
            continue
        r = dict(r)
        if v == "n":
            if not h.get("correct_cell"):
                continue
            r["label"] = h["correct_cell"].strip()
        elif v == "none":
            r["label"] = "NONE"
        out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cell_model", required=True)
    ap.add_argument("--table_model", default=None)
    ap.add_argument("--max_len", type=int, default=192)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tune", choices=("natural", "written"), default=None,
                    help="tuning set; default natural when dev_natural.jsonl exists")
    a = ap.parse_args()
    a.tune = a.tune or ("natural" if "dev_natural" in SETS else "written")
    if a.tune == "natural" and "dev_natural" not in SETS:
        raise SystemExit(f"{BAL}/dev_natural.jsonl not found (set TTG_BAL=TTG_balanced_v2)")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cells = load(DS / "TTG_v1" / CELLS)
    by_pid = build_index(cells)
    tt = table_texts(cells)
    score_all(a, by_pid, tt, out)
    cnum = {c["cell_id"]: parse_number(c["value_text"]) for c in cells}
    rows = {s: json.load(open(out / f"scores_{s}.json", encoding="utf-8")) for s in SETS}

    # B: alpha on the tuning set
    tune_link = rows["dev_natural"] if a.tune == "natural" else rows["dev_written"]
    alphas = [0.0] if not a.table_model else [0.0, 0.25, 0.5, 1.0, 2.0, 4.0]
    tune = {al: link_metrics(tune_link, al)["link@1"] for al in alphas}
    alpha = max(alphas, key=lambda al: (tune[al], -al))
    # C: decision parameters on the tuning set (pos + none)
    dev = (rows["dev_natural"] if a.tune == "natural"
           else rows["dev_written"] + rows["eval_dev_strong"] + rows["eval_dev_none"])
    grid = list(itertools.product([1, 2, 3, 5], [0.5, 1.0, 2.0, 3.0, 5.0, 99.0], [False, True], ELSEWHERE_MODES,
                                  [False, True]))
    scored = [(p, value_metrics(dev, cnum, alpha, p)) for p in grid]
    ok = [(p, m) for p, m in scored if m["A_false_flag"] <= 0.05 and m["C_false_alarm"] <= 0.03]
    best = max(ok or scored, key=lambda pm: (pm[1]["B_caught_gold"], -pm[1]["A_false_flag"]))[0]

    res = {"tune_set": a.tune, "alpha_tuning_link@1": tune, "alpha": alpha,
           "decision_params": dict(zip(("max_rank", "max_margin", "allow_review", "elsewhere", "one_digit"), best)), "sets": {}}
    if "dev_natural" in SETS:
        rr = rows["dev_natural"]
        res["sets"]["dev_natural (tuning)" if a.tune == "natural" else "dev_natural"] = {
            "cell_only": link_metrics(rr, 0.0), "combined": link_metrics(rr, alpha),
            "value_check": value_metrics(rr, cnum, alpha, best)}
    for name, pos, none in (("dev", "eval_dev_strong", "eval_dev_none"), ("test", "eval_test_strong", "eval_test_none"),
                            ("test_medium", "eval_test_medium", "eval_test_none"),
                            ("excluded_v2", "eval_excluded_v2_strong", "eval_excluded_v2_none"),
                            ("excluded_v2_medium", "eval_excluded_v2_medium", "eval_excluded_v2_none")):
        rr = rows[pos] + rows[none]
        res["sets"][name] = {"cell_only": link_metrics(rr, 0.0), "combined": link_metrics(rr, alpha),
                             "value_check": value_metrics(rr, cnum, alpha, best),
                             "value_check_by_elsewhere": {md: value_metrics(rr, cnum, alpha, best[:3] + (md,) + best[4:])
                                                          for md in ELSEWHERE_MODES}}
    if "test_natural" in SETS:
        rr = rows["test_natural"]
        res["sets"]["test_natural"] = {"cell_only": link_metrics(rr, 0.0), "combined": link_metrics(rr, alpha),
                                       "value_check": value_metrics(rr, cnum, alpha, best),
                                       "value_check_by_elsewhere": {md: value_metrics(rr, cnum, alpha, best[:3] + (md,) + best[4:])
                                                                    for md in ELSEWHERE_MODES}}
    hv = human_rows({r["mention_id"]: r for s in ("eval_excluded_v2_strong", "eval_excluded_v2_medium",
                                                     "eval_excluded_v2_none") for r in rows[s]})
    if hv:
        res["sets"]["human_verified_v2"] = {"combined": link_metrics(hv, alpha),
                                            "value_check": value_metrics(hv, cnum, alpha, best),
                                            "value_check_by_elsewhere": {md: value_metrics(hv, cnum, alpha, best[:3] + (md,) + best[4:])
                                                                         for md in ELSEWHERE_MODES}}
    json.dump(res, open(out / "results.json", "w", encoding="utf-8"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
