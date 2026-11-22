"""Choose thresholds on VAL only (never test): grid over slot threshold, number gate, value-less threshold.
Objective = strict triple F1 + relaxed(our-method) triple recall bonus is NOT used; plain strict triple F1 with the
relaxed variant reported for information."""
import itertools, json, sys
from collections import defaultdict
sys.path.insert(0, ".")
import stage2 as S2, score_triples as ST

split = "val"
cands = [json.loads(l) for l in open(S2.D / f"cands_{split}.jsonl", encoding="utf-8")]
papers = {}
for c in cands:
    papers.setdefault(c["pid"], S2.Paper(c["pid"]))
best = None
rows = []
for thr, gate, nt in itertools.product((0.3, 0.45, 0.6, 0.75), (0.3, 0.5, 0.7), (0.7, 0.9, 1.01)):
    lk = S2.Linker({"Model": thr, "Dataset": thr, "Metric": thr}, nt, gate)
    preds = defaultdict(list)
    for c in cands:
        P = papers[c["pid"]]
        k = P.texts.index(c["text"]) if c["text"] in P.texts else None
        if k is not None:
            preds[c["text"]] += lk.predict(P, k)
    r = ST.score(split, preds)
    rows.append((r["triple_F1"], r["value_F1"], thr, gate, nt, r["triple_R"], r["triple_P"]))
    print(rows[-1], flush=True)
rows.sort(reverse=True)
print("BEST", rows[0])
json.dump({"thr": rows[0][2], "gate": rows[0][3], "null_thr": rows[0][4]}, open("results/thresholds.json", "w"))
