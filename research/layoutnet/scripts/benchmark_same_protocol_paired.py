"""Validation and test scores of B1, B2, P1, P2 under the shared text-block protocol of
benchmark_same_protocol.py, with paired comparisons of P2 against each other model:
exact McNemar p on blocks and a paper-level bootstrap interval for errors avoided per 1,000 blocks.

  python research/layoutnet/scripts/benchmark_same_protocol_paired.py <repo root> <out.json>
"""
import json
import sys
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

import numpy as np

ROOT = Path(sys.argv[1])
sys.path.insert(0, str(ROOT / "research/layoutnet"))
from pglayoutnet import CLASS_NAMES, NO_LABEL  # noqa: E402
from pglayoutnet.evaluation import page_units, predict_from_words, prf_report, read_jsonl  # noqa: E402

K = ROOT / "research/layoutnet/outputs/kaggle_runs"
FILES = {
    "B1 LiLT": ("v1_pg-b1-lilt/b1_{s}_predictions.jsonl.gz"),
    "B2 LayoutLMv3": ("v2_pg-b2-layoutlmv3/b2_{s}_predictions.jsonl.gz"),
    "P1 LayoutNet v1": ("v2_pg-p1-pglayoutnet/p1_pglayoutnet_{s}_block_vote_predictions.jsonl.gz"),
    "P2 LayoutNet v2": ("v1_pg-p2-pglayoutnet/p2_pglayoutnet_{s}_block_vote_predictions.jsonl.gz"),
}
CONF = [("table", "figure"), ("body_text", "references_block")]


def mcnemar_exact(b, c):
    n, k = b + c, min(b, c)
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def run(split):
    recs = list(read_jsonl(ROOT / f"research/layoutnet/outputs/data_v2/{split}.jsonl.gz"))
    paper_of = lambda r: r.get("paper") or r["id"].split("_p")[0]
    res, correct, paper_ids = {}, {}, []
    for name, f in FILES.items():
        preds = {p["id"]: p for p in read_jsonl(K / f.format(s=split))}
        ut, up, ok, pids = [], [], [], []
        for r in recs:
            units = [u for u in page_units(r) if u["kind"] == "text"]
            p = preds.get(r["id"])
            upred = predict_from_words(units, p["pred"] if p else [NO_LABEL] * len(r["word_labels"]))
            t = [u["gt"] for u in units]
            ut += t
            up += upred
            ok += [a == b for a, b in zip(t, upred)]
            pids += [paper_of(r)] * len(t)
        rep = prf_report(ut, up)
        conf = Counter((CLASS_NAMES[a], CLASS_NAMES[b] if b != NO_LABEL else "none") for a, b in zip(ut, up) if a != b)
        res[name] = {"n_blocks": len(ut), "blocks_wrong": len(ut) - sum(ok), "block_macro_f1": rep["macro_f1"],
                     "confusions": {f"{a}->{b}": conf.get((a, b), 0) for a, b in CONF}}
        correct[name] = np.array(ok)
        paper_ids = pids
    papers = sorted(set(paper_ids))
    idx = {p: i for i, p in enumerate(papers)}
    pid_arr = np.array([idx[p] for p in paper_ids])
    rng = np.random.default_rng(0)
    p2 = correct["P2 LayoutNet v2"]
    n = len(p2)
    for other in ["B1 LiLT", "B2 LayoutLMv3", "P1 LayoutNet v1"]:
        o = correct[other]
        b, c = int((p2 & ~o).sum()), int((~p2 & o).sum())        # P2 right / other right
        d = np.bincount(pid_arr, weights=(p2.astype(int) - o.astype(int)), minlength=len(papers))
        cnt = np.bincount(pid_arr, minlength=len(papers))
        boots = []
        for _ in range(10000):
            s = rng.integers(0, len(papers), len(papers))
            boots.append(1000 * d[s].sum() / cnt[s].sum())
        res[f"P2 vs {other}"] = {"p2_only_correct": b, "other_only_correct": c,
                                 "mcnemar_exact_p": round(mcnemar_exact(b, c), 4),
                                 "errors_avoided_per_1000": round(1000 * (b - c) / n, 1),
                                 "ci95_per_1000": [round(float(np.percentile(boots, 2.5)), 1),
                                                   round(float(np.percentile(boots, 97.5)), 1)]}
    return res


out = {s: run(s) for s in ("val", "test")}
print(json.dumps(out, indent=1))
json.dump(out, open(sys.argv[2], "w"), indent=1)
