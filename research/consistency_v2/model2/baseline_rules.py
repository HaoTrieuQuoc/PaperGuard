# Rule baseline for Model 2: knowledge.py judges each pair; DATASET-METRIC uses the dataset -> task families seen in
# dev pairs only (an unseen dataset is assumed COMPATIBLE).   python baseline_rules.py [--split val|test]
import argparse, json
from collections import defaultdict
from pathlib import Path

import knowledge as K

HERE = Path(__file__).parent


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def unmark(text):
    for m in ("<a> ", " </a>", "<b> ", " </b>"):
        text = text.replace(m, "")
    return text


def score(rows, pred):
    out = {"acc": round(sum(p == r["label"] for p, r in zip(pred, rows)) / len(rows), 4)}
    f1 = {}
    for c in K.LABELS:
        tp = sum(p == c and r["label"] == c for p, r in zip(pred, rows))
        fp = sum(p == c and r["label"] != c for p, r in zip(pred, rows))
        fn = sum(p != c and r["label"] == c for p, r in zip(pred, rows))
        f1[c] = round(2 * tp / (2 * tp + fp + fn), 4) if tp else 0.0
    present = [c for c in K.LABELS if any(r["label"] == c for r in rows)]
    out["macro_f1"] = round(sum(f1[c] for c in present) / len(present), 4)
    out["per_label_f1"] = f1
    out["per_type_acc"] = {}
    for t in sorted({r["type"] for r in rows}):
        ix = [i for i, r in enumerate(rows) if r["type"] == t]
        out["per_type_acc"][t] = round(sum(pred[i] == rows[i]["label"] for i in ix) / len(ix), 4)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="val", choices=["val", "test"])
    a = ap.parse_args()
    ds_tasks = defaultdict(set)
    for r in load(HERE / "data" / "pairs_dev.jsonl"):
        if r["type"] == "DATASET-METRIC" and r["src"] == "real":
            fam, _ = K.metric_family(r["b"])
            if fam:
                ds_tasks[r["a"]].add(K.TASK.get(fam, fam))
    rows = load(HERE / "data" / f"pairs_{a.split}.jsonl")
    pred = []
    for r in rows:
        t = unmark(r["text"])
        if r["type"] == "METRIC-VALUE":
            p = K.judge_metric_value(r["a"], r["b"], t, t.find(r["b"]))
        elif r["type"] == "HPARAM":
            p = K.judge_hparam(r["a"], r["b"]) or "UNKNOWN"
        elif r["type"] == "OPTIMIZER-HPARAM":
            p = K.judge_optimizer(r["a"], r["b"]) or "UNKNOWN"
        else:
            fam, _ = K.metric_family(r["b"])
            if not fam:
                p = "UNKNOWN"
            elif r["a"] in ds_tasks and K.TASK.get(fam, fam) not in ds_tasks[r["a"]]:
                p = "UNUSUAL"
            else:
                p = "COMPATIBLE"
        pred.append(p)
    res = score(rows, pred)
    (HERE / "runs").mkdir(exist_ok=True)
    json.dump(res, open(HERE / "runs" / f"rules_score_{a.split}.json", "w"), indent=1)
    print(json.dumps(res, indent=1))
