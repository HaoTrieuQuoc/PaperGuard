# Score Model 2 on a pair split: classifier alone, rule baseline, and the hybrid chosen on val
# (rules for HPARAM / OPTIMIZER-HPARAM / datasets seen in dev; classifier for METRIC-VALUE and unseen datasets).
#   python eval_pairs.py --split val|test      -> runs/v2/pairs_score_<split>.json
import argparse, json, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
import knowledge as K                       # noqa: E402
import baseline_rules as B                  # noqa: E402
from pipeline import CompatChecker          # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="val", choices=["val", "test"])
    a = ap.parse_args()
    rows = B.load(HERE / "data" / f"pairs_{a.split}.jsonl")
    chk = CompatChecker(unseen_dataset="model")
    model = chk._model([{**r, "marked": r["text"]} for r in rows])
    seen = chk.seen
    rule, hyb = [], []
    for r, m in zip(rows, model):
        t = B.unmark(r["text"])
        if r["type"] == "METRIC-VALUE":
            p = K.judge_metric_value(r["a"], r["b"], t, t.find(r["b"]))
            h = m
        elif r["type"] == "HPARAM":
            p = h = K.judge_hparam(r["a"], r["b"]) or "UNKNOWN"
        elif r["type"] == "OPTIMIZER-HPARAM":
            p = h = K.judge_optimizer(r["a"], r["b"]) or "UNKNOWN"
        else:
            fam, _ = K.metric_family(r["b"])
            if not fam:
                p = h = "UNKNOWN"
            elif r["a"] in seen:
                p = h = "UNUSUAL" if K.TASK.get(fam, fam) not in seen[r["a"]] else "COMPATIBLE"
            else:
                p, h = "COMPATIBLE", m
        rule.append(p); hyb.append(h)
    res = {name: B.score(rows, pred) for name, pred in (("model", model), ("rules", rule), ("hybrid", hyb))}
    res["n"] = len(rows)
    (HERE / "runs" / "v2").mkdir(parents=True, exist_ok=True)
    json.dump(res, open(HERE / "runs" / "v2" / f"pairs_score_{a.split}.json", "w"), indent=1)
    for name in ("model", "rules", "hybrid"):
        print(name, res[name]["macro_f1"], res[name]["acc"], res[name]["per_type_acc"])
