"""Re-score B1, B2, P1, P2 on the same LayoutNet test set with one protocol (pglayoutnet.evaluation)."""
import json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np

ROOT = Path(sys.argv[1])
sys.path.insert(0, str(ROOT / "research/layoutnet"))
from pglayoutnet import CLASS_NAMES, NO_LABEL
from pglayoutnet.evaluation import read_jsonl, page_units, predict_from_words, prf_report

K = ROOT / "research/layoutnet/outputs/kaggle_runs"
MODELS = {
    "B1 LiLT": K / "v1_pg-b1-lilt/b1_test_predictions.jsonl.gz",
    "B2 LayoutLMv3": K / "v2_pg-b2-layoutlmv3/b2_test_predictions.jsonl.gz",
    "P1 LayoutNet v1": K / "v2_pg-p1-pglayoutnet/p1_pglayoutnet_test_block_vote_predictions.jsonl.gz",
    "P2 LayoutNet v2": K / "v1_pg-p2-pglayoutnet/p2_pglayoutnet_test_block_vote_predictions.jsonl.gz",
}
recs = list(read_jsonl(ROOT / "research/layoutnet/outputs/data_v2/test.jsonl.gz"))
print("pages", len(recs), "keys", sorted(recs[0].keys())[:12])
paper_of = lambda r: r.get("paper") or r["id"].split("_p")[0]

def mcc(t, p, k):
    cm = np.zeros((k, k)); [cm.__setitem__((a, b), cm[a, b] + 1) for a, b in zip(t, p) if b != NO_LABEL]
    tk, pk, c, s = cm.sum(1), cm.sum(0), np.trace(cm), cm.sum()
    return (c * s - tk @ pk) / np.sqrt((s * s - pk @ pk) * (s * s - tk @ tk))

out = {}
per_paper_err = {}
for name, f in MODELS.items():
    preds = {p["id"]: p for p in read_jsonl(f)}
    ut, up, wt, wp = [], [], [], []
    page_ok, paper_ok, perr = [], defaultdict(lambda: True), defaultdict(int)
    for r in recs:
        units = [u for u in page_units(r) if u["kind"] == "text"]
        p = preds.get(r["id"])
        wpred = p["pred"] if p else [NO_LABEL] * len(r["word_labels"])
        upred = predict_from_words(units, wpred)
        t = [u["gt"] for u in units]
        ut += t; up += upred
        bad = sum(a != b for a, b in zip(t, upred))
        page_ok.append(bad == 0); paper_ok[paper_of(r)] &= bad == 0; perr[paper_of(r)] += bad
        for a, b in zip(r["word_labels"], wpred):
            if a != NO_LABEL: wt.append(a); wp.append(b)
    b = prf_report(ut, up); w = prf_report(wt, wp)
    out[name] = {"text_block_macro_f1": b["macro_f1"], "text_block_acc": b["accuracy"],
                 "blocks_wrong": int(sum(a != c for a, c in zip(ut, up))), "n_blocks": len(ut),
                 "mcc": round(float(mcc(ut, up, len(CLASS_NAMES))), 4), "word_macro_f1": w["macro_f1"],
                 "pages_all_correct": round(float(np.mean(page_ok)), 4),
                 "papers_all_correct": round(float(np.mean(list(paper_ok.values()))), 4),
                 "per_class_f1": {c: b[c]["f1"] for c in CLASS_NAMES}}
    per_paper_err[name] = perr

papers = sorted(per_paper_err["P2 LayoutNet v2"])
rng = np.random.default_rng(0)
for other in ["B1 LiLT", "B2 LayoutLMv3", "P1 LayoutNet v1"]:
    d = np.array([per_paper_err[other][q] - per_paper_err["P2 LayoutNet v2"][q] for q in papers])
    boots = [d[rng.integers(0, len(d), len(d))].sum() for _ in range(10000)]
    out[f"P2 vs {other}"] = {"fewer_errors": int(d.sum()), "ci95": [int(np.percentile(boots, 2.5)), int(np.percentile(boots, 97.5))],
                             "papers_better": int((d > 0).sum()), "papers_worse": int((d < 0).sum())}
print(json.dumps(out, indent=1))
json.dump(out, open(sys.argv[2], "w"), indent=1)
