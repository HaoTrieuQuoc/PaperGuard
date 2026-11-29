"""Full production Consistency benchmark (Model 2 FieldTagger v2 -> links() PA1 -> Model 3 FieldCompat)
on the 40-paper clean test split (hand_test.jsonl: 8,595 sentences) and pairs_test.jsonl (1,606 pairs).

Uses the exact deployed models in platform/backend/models/{field_tagger,field_compat}.
Output saved to research/consistency_v2/runs/benchmark_full_test_20261128.json.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))

from paperguard.consistency import fields as F  # noqa: E402

PAIR_TYPES = ("METRIC-VALUE", "HPARAM", "OPTIMIZER-HPARAM", "DATASET-METRIC")
LABELS = ("COMPATIBLE", "UNUSUAL", "INCOMPATIBLE", "UNKNOWN")
TEST_PATH = ROOT / "research" / "consistency_v2" / "model1" / "data" / "hand_test.jsonl"
PAIRS_TEST_PATH = ROOT / "research" / "consistency_v2" / "model2" / "data" / "pairs_test.jsonl"
OUT_PATH = ROOT / "research" / "consistency_v2" / "runs" / "benchmark_full_test_20261128.json"


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if (tp + fp) else 0.0
    r = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * p * r / (p + r) if (p + r) else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "gold": tp + fn, "pred": tp + fp,
            "precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4)}


def ov(a, b):
    return a["s"] < b["e"] and b["s"] < a["e"]


def eval_model3_pairs(checker):
    rows = [json.loads(l) for l in open(PAIRS_TEST_PATH, encoding="utf-8")]
    by_paper = defaultdict(list)
    items = []
    for idx, r in enumerate(rows):
        # Clean plain text & span offsets from marked text for judge_metric_value guard
        raw_marked = r["text"]
        plain = raw_marked.replace("<a> ", "").replace(" </a>", "").replace("<b> ", "").replace(" </b>", "")
        b_pos = plain.find(r["b"])
        pobj = {
            "sid": r["k"], "pid": r["pid"], "type": r["type"],
            "a": r["a"], "b": r["b"], "text": plain,
            "b_span": (max(0, b_pos), max(0, b_pos) + len(r["b"])),
            "marked": raw_marked, "gold": r["label"], "idx": idx, "src": r.get("src", "real"),
        }
        by_paper[r["pid"]].append(pobj)
        items.append(pobj)
    # DATASET-METRIC uses the paper's other sentences as evidence. A generated pair must not serve as evidence
    # for another one, so each generated DATASET-METRIC pair is judged with only the real pairs of its paper.
    for plist in by_paper.values():
        real_dm = [x for x in plist if x["type"] == "DATASET-METRIC" and x["src"] == "real"]
        gen_dm = [x for x in plist if x["type"] == "DATASET-METRIC" and x["src"] != "real"]
        checker([x for x in plist if x not in gen_dm])
        for x in gen_dm:
            ctx = [{k: v for k, v in q.items() if k not in ("label", "by", "groups")} for q in real_dm]
            out = checker(ctx + [x])[-1]
            x["label"], x["by"] = out["label"], out["by"]

    acc = sum(x["label"] == x["gold"] for x in items) / len(items)
    per_label = {}
    for lab in LABELS:
        tp = sum(x["label"] == lab and x["gold"] == lab for x in items)
        fp = sum(x["label"] == lab and x["gold"] != lab for x in items)
        fn = sum(x["label"] != lab and x["gold"] == lab for x in items)
        per_label[lab] = prf(tp, fp, fn)
    macro_f1 = sum(per_label[l]["f1"] for l in LABELS) / len(LABELS)
    per_type_acc = {}
    for t in PAIR_TYPES:
        sub = [x for x in items if x["type"] == t]
        per_type_acc[t] = round(sum(x["label"] == x["gold"] for x in sub) / len(sub), 4) if sub else 0.0
    return {
        "n_pairs": len(items),
        "accuracy": round(acc, 4),
        "macro_f1": round(macro_f1, 4),
        "per_label": per_label,
        "per_type_acc": per_type_acc,
    }


def main():
    eng = F.get_engine()
    if eng is None:
        raise SystemExit("Production models not installed in platform/backend/models/")
    tagger, checker = eng

    rows = [json.loads(l) for l in open(TEST_PATH, encoding="utf-8")]
    pred_all = tagger([r["text"] for r in rows])

    # 1. Model 2 Span F1
    per_exact = {f: Counter() for f in F.FIELDS}
    per_ov = {f: Counter() for f in F.FIELDS}
    # 2. Pair Linking F1
    pair_exact = {t: Counter() for t in PAIR_TYPES}
    pair_ov = {t: Counter() for t in PAIR_TYPES}
    by_paper = defaultdict(list)
    all_pred_pairs = []

    for sid, (r, praw) in enumerate(zip(rows, pred_all)):
        text = r["text"]
        g_raw = r["spans"]
        for f in F.FIELDS:
            gs = [x for x in g_raw if x["label"] == f]
            ps = [x for x in praw if x["label"] == f]
            gset = {(x["s"], x["e"]) for x in gs}
            pset = {(x["s"], x["e"]) for x in ps}
            per_exact[f]["tp"] += len(gset & pset)
            per_exact[f]["fp"] += len(pset - gset)
            per_exact[f]["fn"] += len(gset - pset)
            per_ov[f]["tp"] += sum(any(ov(g, p) for p in ps) for g in gs)
            per_ov[f]["fp"] += sum(not any(ov(g, p) for g in gs) for p in ps)
            per_ov[f]["fn"] += sum(not any(ov(g, p) for p in ps) for g in gs)

        gsp = F.clean_spans(text, g_raw)
        psp = F.clean_spans(text, praw)
        glinks = F.links(text, gsp)
        plinks = F.links(text, psp)

        for t in PAIR_TYPES:
            gl = [(a, b) for ty, a, b in glinks if ty == t]
            pl = [(a, b) for ty, a, b in plinks if ty == t]
            ge = {(a["s"], a["e"], b["s"], b["e"]) for a, b in gl}
            pe = {(a["s"], a["e"], b["s"], b["e"]) for a, b in pl}
            pair_exact[t]["tp"] += len(ge & pe)
            pair_exact[t]["fp"] += len(pe - ge)
            pair_exact[t]["fn"] += len(ge - pe)
            used = set()
            tp_o = 0
            for a, b in pl:
                for gi, (ga, gb) in enumerate(gl):
                    if gi not in used and ov(a, ga) and ov(b, gb):
                        used.add(gi)
                        tp_o += 1
                        break
            pair_ov[t]["tp"] += tp_o
            pair_ov[t]["fp"] += len(pl) - tp_o
            pair_ov[t]["fn"] += len(gl) - tp_o

        for ty, a, b in plinks:
            pobj = {
                "sid": sid, "pid": r["pid"], "type": ty, "text": text,
                "a": text[a["s"]:a["e"]], "b": text[b["s"]:b["e"]],
                "a_span": (a["s"], a["e"]), "b_span": (b["s"], b["e"]),
                "marked": F.mark(text, (a["s"], a["e"]), (b["s"], b["e"])),
            }
            by_paper[r["pid"]].append(pobj)
            all_pred_pairs.append(pobj)

    for plist in by_paper.values():
        checker(plist)

    m2_exact = {f: prf(per_exact[f]["tp"], per_exact[f]["fp"], per_exact[f]["fn"]) for f in F.FIELDS}
    m2_ov = {f: prf(per_ov[f]["tp"], per_ov[f]["fp"], per_ov[f]["fn"]) for f in F.FIELDS}
    m2_tot_e = prf(sum(per_exact[f]["tp"] for f in F.FIELDS),
                   sum(per_exact[f]["fp"] for f in F.FIELDS),
                   sum(per_exact[f]["fn"] for f in F.FIELDS))
    m2_tot_o = prf(sum(per_ov[f]["tp"] for f in F.FIELDS),
                   sum(per_ov[f]["fp"] for f in F.FIELDS),
                   sum(per_ov[f]["fn"] for f in F.FIELDS))
    m2_macro_e = round(sum(m2_exact[f]["f1"] for f in F.FIELDS) / len(F.FIELDS), 4)

    lk_exact = {t: prf(pair_exact[t]["tp"], pair_exact[t]["fp"], pair_exact[t]["fn"]) for t in PAIR_TYPES}
    lk_ov = {t: prf(pair_ov[t]["tp"], pair_ov[t]["fp"], pair_ov[t]["fn"]) for t in PAIR_TYPES}
    lk_tot_e = prf(sum(pair_exact[t]["tp"] for t in PAIR_TYPES),
                   sum(pair_exact[t]["fp"] for t in PAIR_TYPES),
                   sum(pair_exact[t]["fn"] for t in PAIR_TYPES))
    lk_tot_o = prf(sum(pair_ov[t]["tp"] for t in PAIR_TYPES),
                   sum(pair_ov[t]["fp"] for t in PAIR_TYPES),
                   sum(pair_ov[t]["fn"] for t in PAIR_TYPES))

    label_dist = {t: dict(Counter(p["label"] for p in all_pred_pairs if p["type"] == t)) for t in PAIR_TYPES}
    label_tot = dict(Counter(p["label"] for p in all_pred_pairs))
    flagged = [{"pid": p["pid"], "type": p["type"], "label": p["label"], "by": p["by"],
                "a": p["a"], "b": p["b"], "text": p["text"][:200]}
               for p in all_pred_pairs if p["label"] in F.FLAG]

    m3_pairs = eval_model3_pairs(checker)

    print("=== [1] MODEL 2 (FieldTagger v2 Production: STAGE=rule) on 40 CLEAN TEST PAPERS ===")
    print(f"  Micro Exact   : P={m2_tot_e['precision']:.4f} R={m2_tot_e['recall']:.4f} F1={m2_tot_e['f1']:.4f} | Macro Exact F1={m2_macro_e:.4f}")
    print(f"  Micro Overlap : P={m2_tot_o['precision']:.4f} R={m2_tot_o['recall']:.4f} F1={m2_tot_o['f1']:.4f}")
    for f in F.FIELDS:
        e, o = m2_exact[f], m2_ov[f]
        print(f"    {f:<13}: Exact F1={e['f1']:.4f} (P={e['precision']:.4f} R={e['recall']:.4f}) | Overlap F1={o['f1']:.4f}")

    print("\n=== [2] PAIR LINKING (clean_spans + links PA1) on 40 CLEAN TEST PAPERS ===")
    print(f"{'Pair Type':<18} {'Gold':>5} {'Pred':>5} | {'Ex P':>6} {'Ex R':>6} {'Ex F1':>6} | {'Ov F1':>6}")
    for t in PAIR_TYPES:
        e, o = lk_exact[t], lk_ov[t]
        print(f"{t:<18} {e['gold']:>5} {e['pred']:>5} | {e['precision']:>6.4f} {e['recall']:>6.4f} {e['f1']:>6.4f} | {o['f1']:>6.4f}")
    print(f"{'OVERALL (micro)':<18} {lk_tot_e['gold']:>5} {lk_tot_e['pred']:>5} | "
          f"{lk_tot_e['precision']:>6.4f} {lk_tot_e['recall']:>6.4f} {lk_tot_e['f1']:>6.4f} | {lk_tot_o['f1']:>6.4f}")

    print("\n=== [3A] MODEL 3 (FieldCompat Production) END-TO-END on 40 CLEAN TEST PAPERS ===")
    for t in PAIR_TYPES:
        d = label_dist[t]
        print(f"  {t:<18}: COMPAT={d.get('COMPATIBLE',0):>3} UNUSUAL={d.get('UNUSUAL',0):>2} INCOMP={d.get('INCOMPATIBLE',0):>2} UNKNOWN={d.get('UNKNOWN',0):>3}")
    print(f"  {'TOTAL':<18}: COMPAT={label_tot.get('COMPATIBLE',0):>3} UNUSUAL={label_tot.get('UNUSUAL',0):>2} INCOMP={label_tot.get('INCOMPATIBLE',0):>2} UNKNOWN={label_tot.get('UNKNOWN',0):>3}")
    print(f"  Flagged on 40 clean papers: {len(flagged)} ({len(flagged)/40:.2f}/paper)")
    for fl in flagged:
        print(f"    - [{fl['label']}] {fl['type']} ({fl['a']} <-> {fl['b']}) [{fl['pid']}]: {fl['text']}")

    print("\n=== [3B] MODEL 3 (FieldCompat Production) on pairs_test.jsonl (1,606 pairs) ===")
    print(f"  Accuracy={m3_pairs['accuracy']:.4f} | Macro-F1={m3_pairs['macro_f1']:.4f}")
    print("  Per-type Accuracy:", m3_pairs["per_type_acc"])
    print("  Per-label F1:", {l: m3_pairs["per_label"][l]["f1"] for l in LABELS})

    OUT_PATH.write_text(json.dumps({
        "n_papers": 40, "n_sentences": len(rows),
        "model2": {"micro_exact": m2_tot_e, "macro_exact_f1": m2_macro_e, "micro_overlap": m2_tot_o,
                   "by_field_exact": m2_exact, "by_field_overlap": m2_ov},
        "linking": {"micro_exact": lk_tot_e, "micro_overlap": lk_tot_o,
                    "by_type_exact": lk_exact, "by_type_overlap": lk_ov},
        "model3_clean_40": {"total": label_tot, "by_type": label_dist, "flagged": flagged,
                            "flagged_per_paper": round(len(flagged) / 40, 3)},
        "model3_pairs_test": m3_pairs,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved -> {OUT_PATH}")


if __name__ == "__main__":
    main()
