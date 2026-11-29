"""Per-class precision / recall / F1, accuracy and MCC of B1, B2, P1, P2 on the test split,
with the shared text-block protocol of benchmark_same_protocol.py.

  python research/layoutnet/scripts/benchmark_per_class.py <repo root> <out.json>
"""
import json, sys
from pathlib import Path
import numpy as np
ROOT = Path(sys.argv[1])
sys.path.insert(0, str(ROOT / "research/layoutnet"))
from pglayoutnet import CLASS_NAMES, NO_LABEL  # noqa: E402
from pglayoutnet.evaluation import page_units, predict_from_words, prf_report, read_jsonl  # noqa: E402
K = ROOT / "research/layoutnet/outputs/kaggle_runs"
FILES = {"B1 LiLT": "v1_pg-b1-lilt/b1_test_predictions.jsonl.gz",
         "B2 LayoutLMv3": "v2_pg-b2-layoutlmv3/b2_test_predictions.jsonl.gz",
         "P1 LayoutNet v1": "v2_pg-p1-pglayoutnet/p1_pglayoutnet_test_block_vote_predictions.jsonl.gz",
         "P2 LayoutNet v2": "v1_pg-p2-pglayoutnet/p2_pglayoutnet_test_block_vote_predictions.jsonl.gz"}
recs = list(read_jsonl(ROOT / "research/layoutnet/outputs/data_v2/test.jsonl.gz"))
def mcc(t, p, k):
    cm = np.zeros((k, k))
    for a, b in zip(t, p):
        if b != NO_LABEL: cm[a, b] += 1
    tk, pk, c, s = cm.sum(1), cm.sum(0), np.trace(cm), cm.sum()
    return float((c * s - tk @ pk) / np.sqrt((s * s - pk @ pk) * (s * s - tk @ tk)))
out = {}
for name, f in FILES.items():
    preds = {p["id"]: p for p in read_jsonl(K / f)}
    ut, up = [], []
    for r in recs:
        units = [u for u in page_units(r) if u["kind"] == "text"]
        p = preds.get(r["id"])
        up += predict_from_words(units, p["pred"] if p else [NO_LABEL] * len(r["word_labels"]))
        ut += [u["gt"] for u in units]
    rep = prf_report(ut, up)
    out[name] = {"accuracy": rep["accuracy"], "macro_f1": rep["macro_f1"], "mcc": round(mcc(ut, up, len(CLASS_NAMES)), 4),
                 "n": rep["n"], "per_class": {c: rep[c] for c in CLASS_NAMES}}
json.dump(out, open(sys.argv[2], "w"), indent=1)
for n, v in out.items():
    print(n, v["accuracy"], v["macro_f1"], v["mcc"])
