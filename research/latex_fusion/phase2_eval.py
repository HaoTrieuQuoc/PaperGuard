"""Rank of the gold cell among all cells of the paper, for a TTG ranker, on TTG_latex_v1 select (val) / holdout (dev).

  python phase2_eval.py --model <dir with config.json> --tag base     -> results/phase2_rank_<tag>.json

Raw cross-encoder logits only (no page / lexical re-ranking), as train_ce2.py reports link@k. Inference only.
"""
import argparse, json, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))
DS = ROOT / "research" / "datasets" / "TTG_latex_v1"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--tag", required=True)
    a = ap.parse_args()
    from paperguard.consistency.ttg_linker import Ranker, query
    rk = Ranker(a.model)
    cells = defaultdict(list)
    for l in open(DS / "cells_latex.jsonl", encoding="utf-8"):
        c = json.loads(l)
        cells[c["pid"]].append(c)
    out = {}
    for name in ("select", "holdout"):
        ranks = []
        for l in open(DS / f"{name}.jsonl", encoding="utf-8"):
            m = json.loads(l)
            if m["label"] == "NONE":
                continue
            pool = cells[m["pid"]]
            sc = rk.scores(query(m["text"], m["prev"]), [c["text"] for c in pool])
            g = next(i for i, c in enumerate(pool) if c["cell_id"] == m["label"])
            ranks.append(sum(s > sc[g] for s in sc))
        n = len(ranks)
        out[name] = {"n": n, "link@1": round(sum(r < 1 for r in ranks) / n, 3), "link@5": round(sum(r < 5 for r in ranks) / n, 3),
                     "link@20": round(sum(r < 20 for r in ranks) / n, 3), "mrr": round(sum(1 / (r + 1) for r in ranks) / n, 3)}
        print(name, out[name], flush=True)
    (HERE / "results" / f"phase2_rank_{a.tag}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
