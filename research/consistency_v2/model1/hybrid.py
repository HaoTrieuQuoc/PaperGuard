# Model 1 hybrid: SciBERT spans combined with the regex rules (rules.py) for the rule-friendly labels.
# Per label, one strategy:
#   model    keep the model's spans only
#   rule     drop the model's spans of that label, add the rule's (where they do not overlap another model span)
#   union    model spans + rule spans that overlap no model span
#   override rule spans win: model spans that overlap a rule span are removed
# The strategy per label is chosen on val only (--grid). Test is scored once with the chosen config (--split test).
#   python hybrid.py --grid                 -> try all combos on val, write runs/v1/hybrid_config.json
#   python hybrid.py --split test           -> apply the saved config to runs/v1/fieldtagger/pred_test.jsonl
import argparse, itertools, json

import rules as R
from eval_test import HERE, load, score

LABELS = ("STAGE", "HPARAM_VALUE", "OPTIMIZER")
STRATS = ("model", "rule", "union", "override")
RUN = HERE / "runs" / "v1"
ov = lambda a, b: a["s"] < b["e"] and b["s"] < a["e"]


def combine(model_spans, rule_spans, cfg):
    out = list(model_spans)
    for lab in LABELS:
        st = cfg[lab]
        rs = [r for r in rule_spans if r["label"] == lab]
        if st == "model" or not rs and st != "rule":
            continue
        if st == "rule":
            out = [m for m in out if m["label"] != lab]
            out += [r for r in rs if not any(ov(r, m) for m in out)]
        elif st == "union":
            out += [r for r in rs if not any(ov(r, m) for m in out)]
        elif st == "override":
            out = [m for m in out if not any(ov(m, r) for r in rs)] + rs
    return sorted(out, key=lambda x: (x["s"], x["e"]))


def inputs(split):
    gold = load(HERE / "data" / f"hand_{split}.jsonl")
    pred = load(RUN / "fieldtagger" / f"pred_{split}.jsonl")
    assert [(g["pid"], g["k"]) for g in gold] == [(p["pid"], p["k"]) for p in pred]
    rule = [[{"s": s, "e": e, "label": l} for s, e, l in R.find(g["text"]) if l in LABELS] for g in gold]
    return gold, [p["spans"] for p in pred], rule


def run(gold, pred, rule, cfg):
    return score(gold, [combine(p, r, cfg) for p, r in zip(pred, rule)])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--grid", action="store_true")
    ap.add_argument("--split", default="val", choices=["val", "test"])
    a = ap.parse_args()
    if a.grid:
        gold, pred, rule = inputs("val")
        res = []
        for combo in itertools.product(STRATS, repeat=len(LABELS)):
            cfg = dict(zip(LABELS, combo))
            m = run(gold, pred, rule, cfg)
            res.append((m["exact_f1"], cfg, m))
        res.sort(key=lambda x: -x[0])
        base = next(m for f, c, m in res if all(v == "model" for v in c.values()))
        print("model only     exact_f1", base["exact_f1"], "macro", base["macro_exact_f1"])
        for f, c, m in res[:8]:
            print(f"{f:.4f} macro {m['macro_exact_f1']:.4f}", c)
        best_f, best_cfg, best_m = res[0]
        for lab in LABELS:
            print(f"{lab:13s} v1 {base['per_type'][lab]['exact_f1']:.4f} -> hybrid {best_m['per_type'][lab]['exact_f1']:.4f}"
                  f"  ({best_cfg[lab]})")
        json.dump({"config": best_cfg, "val": best_m, "val_model_only": base}, open(RUN / "hybrid_config.json", "w"), indent=1)
    else:
        cfg = json.load(open(RUN / "hybrid_config.json"))["config"]
        gold, pred, rule = inputs(a.split)
        m = run(gold, pred, rule, cfg)
        json.dump(m, open(RUN / f"hybrid_score_{a.split}.json", "w"), indent=1)
        print(json.dumps(m, indent=1))
