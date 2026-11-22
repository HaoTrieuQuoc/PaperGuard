# Non-ML baseline for Model 1: dictionary lookup (dict/train.json, built from dev+val only) + the regex rules.
# Unlike the silver drafts, it uses no per-paper signals (titles, LaTeX, tables), so it is not anchored to the hand labels.
#   python baseline_dict.py [--split val|test]
import argparse, json, re
from pathlib import Path

import rules as R
from eval_test import HERE, load, score

PRIORITY = ("OPTIMIZER", "HPARAM_NAME", "METRIC", "DATASET", "MODEL")  # a name in two lists takes the first
NUMBER = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?\s?%|\d*\.\d+)(?![\w.])")


def build_matcher(split):
    if split == "val":   # dict/train.json holds val names too: for a fair val score, rebuild it from dev spans only
        d = {}
        for r in load(HERE / "data" / "hand_dev.jsonl"):
            for sp in r["spans"]:
                if sp["label"] in PRIORITY:
                    d.setdefault(sp["label"], set()).add(r["text"][sp["s"]:sp["e"]])
    else:                # test: the full dev+val dictionary
        d = json.load(open(HERE / "dict" / "train.json", encoding="utf-8"))
    lab = {}
    for L in PRIORITY:
        for name in d.get(L, []):
            if len(name) >= 2:
                lab.setdefault(name, L)
    alt = "|".join(re.escape(n) for n in sorted(lab, key=len, reverse=True))
    return re.compile(r"(?<![\w-])(?:" + alt + r")(?![\w-]|\.\d)"), lab


def tag(text, rx, lab):
    spans = [(s, e, L) for s, e, L in R.find(text)]
    free = lambda s, e: not any(a < e and s < b for a, b, _ in spans)
    for m in rx.finditer(text):
        if free(m.start(), m.end()):
            spans.append((m.start(), m.end(), lab[m.group(0)]))
    if any(L == "METRIC" for _, _, L in spans):         # result numbers only in sentences that name a metric
        for m in NUMBER.finditer(text):
            if free(m.start(1), m.end(1)):
                spans.append((m.start(1), m.end(1), "VALUE"))
    return [{"s": s, "e": e, "label": L} for s, e, L in sorted(spans)]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="val", choices=["val", "test"])
    a = ap.parse_args()
    gold = load(HERE / "data" / f"hand_{a.split}.jsonl")
    rx, lab = build_matcher(a.split)
    res = score(gold, [tag(r["text"], rx, lab) for r in gold])
    dst = HERE / "runs" / f"dict_score_{a.split}.json"
    dst.parent.mkdir(exist_ok=True)
    json.dump(res, open(dst, "w"), indent=1)
    print({k: v for k, v in res.items() if k != "per_type"})
    for t, v in res["per_type"].items():
        print(f"{t:13s} P {v['exact_p']:.3f} R {v['exact_r']:.3f} F1 {v['exact_f1']:.3f}  gold {v['gold']}")
