"""Tune the value-check flag rules on DEV only, then apply them once to test and the Test_Matcher v2 papers.

Input: runs/value_check/{dev,test,excluded_v2}.json (value_check.py with top-10 scores per mention).
A flag (CONTRADICTION / REVIEW) on cell c is kept only when:
  * rank(c) <= max_rank                         (c is near the top of the model ranking)
  * score(top1) - score(c) <= max_margin        (c is not much worse than the best cell)
  * kinds allowed: CONTRADICTION only, or CONTRADICTION + REVIEW
  * value-elsewhere rule (value_check.elsewhere): off / table / paper
Objective on dev: maximise caught-on-gold (scenario B) subject to
  false flags on consistent numbers (A) <= 5% and false alarms on NONE numbers (C) <= 3%.
Ties: fewer false flags.

  python tune_flags.py
"""
from __future__ import annotations

import itertools
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.environ.get("PG_SRC", str(HERE.parents[1] / "platform" / "backend" / "src")))
from paperguard.consistency.anchor import num_agree  # noqa: E402
from paperguard.consistency.numbers import near_miss, parse_number  # noqa: E402

from train_ce import CELLS, DS, load  # noqa: E402
from value_check import ELSEWHERE_MODES, REL_REVIEW, compatible, elsewhere, factor  # noqa: E402

K = 5


def decide(n, ids, scores, cnum, max_rank, max_margin, allow_review, mode="off", pool=None):
    d, cid = _decide(n, ids, scores, cnum, max_rank, max_margin, allow_review)
    return elsewhere(n, d, cid, pool, cnum, mode)


def _decide(n, ids, scores, cnum, max_rank, max_margin, allow_review):
    for cid in ids[:K]:
        c = cnum.get(cid)
        if c is not None and num_agree(n, c):
            return "SUPPORTED", cid
    comp = [(r, cid) for r, cid in enumerate(ids[:K]) if compatible(n, cnum.get(cid))]
    ok = lambda r: r < max_rank and scores[0] - scores[r] <= max_margin
    for r, cid in comp:
        c = cnum[cid]
        if ok(r) and near_miss(n, c, *factor(n, c)):
            return "CONTRADICTION", cid
    if allow_review:
        for r, cid in comp:
            c = cnum[cid]
            fa, fc = factor(n, c)
            if ok(r) and n.decimals == c.decimals and c.value and \
                    abs(n.value * fa - c.value * fc) / abs(c.value * fc) <= REL_REVIEW:
                return "REVIEW", cid
    return "UNLINKED", None


def evaluate(rows, cnum, p, pools):
    a = b = c = an = bn = cn = flag_other = 0
    for x in rows:
        ids, sc = x["top10"], x["top10_scores"]
        pool = pools.get(x["mention_id"].split(":")[0], [])
        if x["kind"] == "pos":
            an += 1
            d, _ = decide(parse_number(x["value"]), ids, sc, cnum, *p, pool=pool)
            a += d in ("CONTRADICTION", "REVIEW")
            if x.get("perturbed"):
                bn += 1
                d2, cid = decide(parse_number(x["perturbed"][1]), ids, sc, cnum, *p, pool=pool)
                if d2 in ("CONTRADICTION", "REVIEW"):
                    b += cid == x["gold"]
                    flag_other += cid != x["gold"]
        else:
            cn += 1
            d, _ = decide(parse_number(x["value"]), ids, sc, cnum, *p, pool=pool)
            c += d in ("CONTRADICTION", "REVIEW")
    return {"A_false_flag": round(a / max(an, 1), 3), "B_caught_gold": round(b / max(bn, 1), 3),
            "B_flag_wrong_cell": round(flag_other / max(bn, 1), 3), "C_false_alarm": round(c / max(cn, 1), 3),
            "n": [an, bn, cn], "counts": {"A": a, "B": b, "B_wrong": flag_other, "C": c}}


def main():
    cells = load(DS / "TTG_v1" / CELLS)
    cnum = {c["cell_id"]: parse_number(c["value_text"]) for c in cells}
    pools = {}
    for c in cells:
        pools.setdefault(c["pid"], []).append(c["cell_id"])
    rows = {s: json.load(open(HERE / "runs" / "value_check" / f"{s}.json", encoding="utf-8"))["details"]
            for s in ("dev", "test", "excluded_v2")}
    grid = list(itertools.product([1, 2, 3, 5], [0.5, 1.0, 2.0, 3.0, 5.0, 99.0], [False, True], ELSEWHERE_MODES))
    scored = [(p, evaluate(rows["dev"], cnum, p, pools)) for p in grid]
    ok = [(p, m) for p, m in scored if m["A_false_flag"] <= 0.05 and m["C_false_alarm"] <= 0.03]
    best = max(ok or scored, key=lambda pm: (pm[1]["B_caught_gold"], -pm[1]["A_false_flag"]))
    print("dev grid size", len(grid), "feasible", len(ok))
    print("chosen on dev:", dict(zip(("max_rank", "max_margin", "allow_review", "elsewhere"), best[0])), best[1])
    untuned = (5, 99.0, True, "off")
    out = {"chosen": best[0], "dev": best[1]}
    for s in ("test", "excluded_v2"):
        out[s] = {"tuned": evaluate(rows[s], cnum, best[0], pools), "untuned_scan": evaluate(rows[s], cnum, untuned, pools)}
        print(s, json.dumps(out[s]))
    json.dump(out, open(HERE / "runs" / "value_check" / "tuned.json", "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
