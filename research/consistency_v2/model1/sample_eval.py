"""Blind accuracy check of the silver labeller on random sentences (dev + val only, never test).

  python sample_eval.py export --run 1      -> review/rand1.txt   (plain text, no silver markup: label blind)
  python sample_eval.py score  --run 1      -> P / R / F1 per label of silver vs review/rand1_done.txt

Run r draws 100 sentences with seed 1000 + r from every body sentence of dev and val, skipping sentences already
hand-corrected and sentences drawn by another run, so the runs are disjoint.
A line of the export:  <split>:<row> <TAB> <paper title> <TAB> <sentence>
A line of *_done.txt:  same, with [span|LABEL] markup added to the sentence only.
"""
from __future__ import annotations

import argparse, json, random, re
from collections import Counter, defaultdict
from pathlib import Path

import review as RV

HERE = Path(__file__).resolve().parent
REV = HERE / "review"
N = 100


def rows(split):
    return [json.loads(l) for l in open(RV.DATA / f"silver_{split}.jsonl", encoding="utf-8")]


def titles():
    import sys
    sys.path.insert(0, str(HERE.parents[1] / "latex_fusion"))
    import unified as U
    sp = json.load(open(U.OUT / "splits.json"))
    out = {}
    for pid in sp["dev"] + sp["val"]:
        out[pid] = json.load(open(U.OUT / "latex" / f"{pid}.json", encoding="utf-8"))["title"]
    return out


def taken(run):
    used = set()
    for f in REV.glob("dev_b*_done.txt"):
        used |= {("dev", int(l.split("\t")[0])) for l in open(f, encoding="utf-8") if l[:1].isdigit()}
    for f in REV.glob("rand*.txt"):
        if not re.fullmatch(r"rand\d+\.txt", f.name) or f.name == f"rand{run}.txt":
            continue
        for l in open(f, encoding="utf-8"):
            if not l.startswith("#") and l.strip():
                s, i = l.split("\t")[0].split(":")
                used.add((s, int(i)))
    return used


def export(run):
    pool = [(s, i) for s in ("dev", "val") for i, _ in enumerate(rows(s))]
    used = taken(run)
    pool = [x for x in pool if x not in used]
    random.Random(1000 + run).shuffle(pool)
    pick = sorted(pool[:N])
    data = {s: rows(s) for s in ("dev", "val")}
    tit = titles()
    with open(REV / f"rand{run}.txt", "w", encoding="utf-8") as f:
        f.write("# split:row <TAB> paper title <TAB> sentence. Labels: " + ", ".join(RV.LABELS) + "\n")
        for s, i in pick:
            r = data[s][i]
            f.write(f"{s}:{i}\t{tit[r['pid']]}\t{r['text'].replace(chr(9), ' ').replace(chr(10), ' ')}\n")
    print(f"run {run}: {len(pick)} sentences -> rand{run}.txt")


def score(run):
    data = {s: rows(s) for s in ("dev", "val")}
    c = defaultdict(Counter)
    n = 0
    errs = []
    for l in open(REV / f"rand{run}_done.txt", encoding="utf-8"):
        if l.startswith("#") or not l.strip():
            continue
        key, _t, body = l.rstrip("\n").split("\t", 2)
        s, i = key.split(":")
        r = data[s][int(i)]
        plain, gold = RV.unmark(body)
        ref = r["text"].replace("\t", " ").replace("\n", " ")
        assert plain == ref, f"{key}: text changed\n{plain}\n{ref}"
        n += 1
        g = {(x["s"], x["e"], x["label"]) for x in gold}
        p = {(x["s"], x["e"], x["label"]) for x in r["spans"]}
        for lab in RV.LABELS:
            gl, pl = {x for x in g if x[2] == lab}, {x for x in p if x[2] == lab}
            c[lab]["tp"] += len(gl & pl); c[lab]["fp"] += len(pl - gl); c[lab]["fn"] += len(gl - pl)
        for x in sorted(p - g):
            errs.append(f"FP {x[2]:12s} {ref[x[0]:x[1]]!r}  [{key}]")
        for x in sorted(g - p):
            errs.append(f"FN {x[2]:12s} {ref[x[0]:x[1]]!r}  [{key}]")
    res = {}
    tot = Counter()
    print(f"run {run}: silver vs hand labels on {n} random sentences (exact span + label)")
    for lab in RV.LABELS:
        tp, fp, fn = c[lab]["tp"], c[lab]["fp"], c[lab]["fn"]
        tot.update(c[lab])
        p = tp / (tp + fp) if tp + fp else None
        rc = tp / (tp + fn) if tp + fn else None
        f1 = 2 * p * rc / (p + rc) if p and rc else (0.0 if p is not None and rc is not None else None)
        res[lab] = {"gold": tp + fn, "pred": tp + fp, "P": p, "R": rc, "F1": f1}
        fmt = lambda v: "  -  " if v is None else f"{v:.2f}"
        print(f"  {lab:13s} gold {tp + fn:3d} pred {tp + fp:3d}  P {fmt(p)}  R {fmt(rc)}  F1 {fmt(f1)}")
    tp, fp, fn = tot["tp"], tot["fp"], tot["fn"]
    P, Rc = tp / (tp + fp), tp / (tp + fn)
    res["micro"] = {"gold": tp + fn, "pred": tp + fp, "P": P, "R": Rc, "F1": 2 * P * Rc / (P + Rc)}
    print(f"  {'micro':13s} gold {tp + fn:3d} pred {tp + fp:3d}  P {P:.2f}  R {Rc:.2f}  F1 {res['micro']['F1']:.2f}")
    json.dump({"run": run, "sentences": n, "labels": res}, open(REV / f"rand{run}_score.json", "w"), indent=1)
    (REV / f"rand{run}_errors.txt").write_text("\n".join(errs), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["export", "score"])
    ap.add_argument("--run", type=int, required=True)
    a = ap.parse_args()
    (export if a.cmd == "export" else score)(a.run)
