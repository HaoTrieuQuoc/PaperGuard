"""labels/<split>_labels.txt (index fact cands) + candidates.jsonl -> LatexPDF_v1/gold/<split>/labels.jsonl"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "research" / "datasets" / "LatexPDF_v1" / "gold"


def main(split):
    cands = [json.loads(l) for l in open(OUT / split / "candidates.jsonl", encoding="utf-8")]
    rows = {}
    for line in open(HERE / "labels" / f"{split}_labels.txt", encoding="utf-8"):
        body, _, note = line.partition("#")
        f = body.split()
        if not f:
            continue
        i, fact, cs = int(f[0]), f[1], f[2]
        m = cands[i]
        idx = [] if cs == "-" else [int(x) for x in cs.split(",")]
        assert all(k < len(m["candidates"]) for k in idx), (i, idx)
        assert fact in ("R", "O"), (i, fact)
        rows[i] = {"mid": m["mid"], "pdf_id": m["pdf_id"], "value": m["value"],
                   "fact": "result" if fact == "R" else "other",
                   "cells": [m["candidates"][k]["id"] for k in idx], "checked_by": "claude", "note": note.strip()}
    missing = [i for i in range(len(cands)) if i not in rows]
    assert not missing, f"unlabelled: {missing[:20]}"
    with open(OUT / split / "labels.jsonl", "w", encoding="utf-8") as fo:
        for i in range(len(cands)):
            fo.write(json.dumps(rows[i], ensure_ascii=False) + "\n")
    n_link = sum(1 for r in rows.values() if r["cells"])
    n_cand = sum(1 for m in cands if m["candidates"])
    print(f"{split}: {len(rows)} mentions, {sum(r['fact'] == 'result' for r in rows.values())} result, "
          f"{n_cand} with candidates, {n_link} linked, "
          f"{sum(1 for r in rows.values() if r['cells'] and all(c[0] == 'latex' for c in r['cells']))} linked to LaTeX-only cells")


if __name__ == "__main__":
    main(sys.argv[1])
