"""Hand-correction files for Model 1 silver labels.

  python review.py export --split dev --n 1500 [--seed 7]   -> review/<split>_bNN.txt  (100 sentences per batch)
  python review.py import --split dev                       -> data/gold_<split>.jsonl from every corrected batch
  python review.py diff --split dev                          -> precision / recall of silver vs corrected, per label

A batch line:   <id> <TAB> <text with [span|LABEL] markup>
Correct a line by editing the markup only (add, remove or relabel brackets); the plain text must stay identical.
A corrected batch is renamed to *_done.txt; only *_done.txt files are imported.
Selection (dev / val): every sentence with a Claude-labelled fact, every sentence with a regex setting span,
then a random sample of the remaining experiment sentences (with and without spans, to find misses).
"""
from __future__ import annotations

import argparse, json, random, re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA, REV = HERE / "data", HERE / "review"
LABELS = ["DATASET", "MODEL", "METRIC", "STAGE", "OPTIMIZER", "HPARAM_NAME", "HPARAM_VALUE", "VALUE"]
MARK = re.compile(r"\[([^\[\]|]+)\|(" + "|".join(LABELS) + r")\]")


def mark(text, spans):
    out, i = [], 0
    for sp in sorted(spans, key=lambda x: x["s"]):
        out.append(text[i:sp["s"]])
        out.append(f"[{text[sp['s']:sp['e']]}|{sp['label']}]")
        i = sp["e"]
    out.append(text[i:])
    return "".join(out).replace("\t", " ").replace("\n", " ")


def unmark(line):
    spans, plain, i = [], [], 0
    for m in MARK.finditer(line):
        plain.append(line[i:m.start()])
        s = sum(len(x) for x in plain)
        plain.append(m.group(1))
        spans.append({"s": s, "e": s + len(m.group(1)), "label": m.group(2)})
        i = m.end()
    plain.append(line[i:])
    return "".join(plain), spans


def load(split):
    return [json.loads(l) for l in open(DATA / f"silver_{split}.jsonl", encoding="utf-8")]


def export(split, n, seed):
    rows = load(split)
    rng = random.Random(seed)
    setting = {"OPTIMIZER", "HPARAM_NAME", "HPARAM_VALUE"}
    first = [i for i, r in enumerate(rows) if r["has_gold"]]
    second = [i for i, r in enumerate(rows) if not r["has_gold"] and any(s["label"] in setting for s in r["spans"])]
    rest = [i for i, r in enumerate(rows) if i not in set(first) | set(second) and r["section"] == "experiments"]
    rng.shuffle(second)
    rng.shuffle(rest)
    pick = (first + second + rest)[:n]
    rng.shuffle(pick)                                   # mix sources inside every batch
    REV.mkdir(exist_ok=True)
    for b in range(0, len(pick), 100):
        with open(REV / f"{split}_b{b // 100:02d}.txt", "w", encoding="utf-8") as f:
            f.write("# id <TAB> sentence with [span|LABEL] markup. Labels: " + ", ".join(LABELS) + "\n")
            for i in pick[b:b + 100]:
                f.write(f"{i}\t{mark(rows[i]['text'], rows[i]['spans'])}\n")
    print(f"{split}: {len(pick)} sentences ({len(first)} with facts, {min(len(second), max(0, n - len(first)))} "
          f"setting, rest sampled) in {(len(pick) + 99) // 100} batches")


def corrected(split):
    rows = load(split)
    out = {}
    for f in sorted(REV.glob(f"{split}_b*_done.txt")):
        for line in open(f, encoding="utf-8"):
            if line.startswith("#") or not line.strip():
                continue
            i, _, body = line.rstrip("\n").partition("\t")
            plain, spans = unmark(body)
            ref = rows[int(i)]["text"].replace("\t", " ").replace("\n", " ")
            assert plain == ref, f"{f.name} id {i}: text changed\n{plain}\n{ref}"
            out[int(i)] = spans
    return rows, out


def do_import(split):
    rows, out = corrected(split)
    with open(DATA / f"gold_{split}.jsonl", "w", encoding="utf-8") as f:
        for i, spans in sorted(out.items()):
            r = rows[i]
            f.write(json.dumps({"pid": r["pid"], "k": r["k"], "section": r["section"], "text": r["text"],
                                "spans": spans, "checked_by": "claude"}, ensure_ascii=False) + "\n")
    print(f"{split}: {len(out)} corrected sentences -> gold_{split}.jsonl")


def diff(split):
    rows, out = corrected(split)
    c = defaultdict(Counter)
    for i, gold in out.items():
        g = {(s["s"], s["e"], s["label"]) for s in gold}
        p = {(s["s"], s["e"], s["label"]) for s in rows[i]["spans"]}
        for lab in LABELS:
            gl = {x for x in g if x[2] == lab}
            pl = {x for x in p if x[2] == lab}
            c[lab]["tp"] += len(gl & pl)
            c[lab]["fp"] += len(pl - gl)
            c[lab]["fn"] += len(gl - pl)
    print(f"{split}: silver vs corrected on {len(out)} sentences (exact span + label)")
    for lab in LABELS:
        tp, fp, fn = c[lab]["tp"], c[lab]["fp"], c[lab]["fn"]
        p = tp / (tp + fp) if tp + fp else 0
        r = tp / (tp + fn) if tp + fn else 0
        print(f"  {lab:13s} gold {tp + fn:4d}  P {p:.2f}  R {r:.2f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["export", "import", "diff"])
    ap.add_argument("--split", default="dev")
    ap.add_argument("--n", type=int, default=1500)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    {"export": lambda: export(a.split, a.n, a.seed), "import": lambda: do_import(a.split),
     "diff": lambda: diff(a.split)}[a.cmd]()
