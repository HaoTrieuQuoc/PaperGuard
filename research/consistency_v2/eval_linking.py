"""Benchmark pair linking (Model 1 FieldTagger + clean_spans + fields.links) on the test split.

Measures how accurately the production Consistency pipeline links the 4 pair types:
  - METRIC-VALUE
  - HPARAM (HPARAM_NAME - HPARAM_VALUE)
  - OPTIMIZER-HPARAM (OPTIMIZER - HPARAM_NAME)
  - DATASET-METRIC (DATASET - METRIC)

For every sentence in `model1/data/hand_<split>.jsonl`:
  - Gold pairs:      fields.links(text, clean_spans(text, gold_spans))
  - Predicted pairs: fields.links(text, clean_spans(text, model1_hybrid_spans))

Reports Exact-span and Text-match Precision / Recall / F1 per pair type, error attribution
(missing span A, missing span B, boundary shift, linker-only diff), and the 4-label
distribution (COMPATIBLE / UNUSUAL / INCOMPATIBLE / UNKNOWN) from Model 2.

Usage:
  python research/consistency_v2/eval_linking.py --split test
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))

from paperguard.consistency import fields as F  # noqa: E402

PAIR_TYPES = ("METRIC-VALUE", "HPARAM", "OPTIMIZER-HPARAM", "DATASET-METRIC")
LABELS = ("COMPATIBLE", "UNUSUAL", "INCOMPATIBLE", "UNKNOWN")


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if (tp + fp) else 0.0
    r = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * p * r / (p + r) if (p + r) else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "gold": tp + fn, "pred": tp + fp,
            "precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4)}


def norm(s: str) -> str:
    return " ".join(s.strip().lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test", choices=("dev", "val", "test"))
    ap.add_argument("--out", default=None, help="Optional JSON output path")
    args = ap.parse_args()

    data_path = ROOT / "research" / "consistency_v2" / "model1" / "data" / f"hand_{args.split}.jsonl"
    rows = [json.loads(l) for l in open(data_path, encoding="utf-8")]

    eng = F.get_engine()
    if eng is None:
        raise SystemExit("Consistency models not found in platform/backend/models/{field_tagger,field_compat}")
    tagger, checker = eng

    texts = [r["text"] for r in rows]
    pred_spans_all = tagger(texts)

    exact_counts = {t: Counter() for t in PAIR_TYPES}
    text_counts = {t: Counter() for t in PAIR_TYPES}
    fn_reasons = {t: Counter() for t in PAIR_TYPES}
    fp_samples = defaultdict(list)
    fn_samples = defaultdict(list)

    all_pred_pairs = []
    by_paper = defaultdict(list)

    for sid, (r, pred_raw) in enumerate(zip(rows, pred_spans_all)):
        text = r["text"]
        gold_sp = F.clean_spans(text, r["spans"])
        pred_sp = F.clean_spans(text, pred_raw)

        gold_links = F.links(text, gold_sp)
        pred_links = F.links(text, pred_sp)

        pred_span_set = {(x["s"], x["e"], x["label"]) for x in pred_sp}
        pred_span_ov = lambda x: any(x["s"] < y["e"] and y["s"] < x["e"] and x["label"] == y["label"] for y in pred_sp)

        # Group by pair type
        for t in PAIR_TYPES:
            g_exact = {(a["s"], a["e"], b["s"], b["e"]) for ty, a, b in gold_links if ty == t}
            p_exact = {(a["s"], a["e"], b["s"], b["e"]) for ty, a, b in pred_links if ty == t}
            exact_counts[t]["tp"] += len(g_exact & p_exact)
            exact_counts[t]["fp"] += len(p_exact - g_exact)
            exact_counts[t]["fn"] += len(g_exact - p_exact)

            g_txt = Counter((norm(text[a["s"]:a["e"]]), norm(text[b["s"]:b["e"]])) for ty, a, b in gold_links if ty == t)
            p_txt = Counter((norm(text[a["s"]:a["e"]]), norm(text[b["s"]:b["e"]])) for ty, a, b in pred_links if ty == t)
            tp_t = sum((g_txt & p_txt).values())
            text_counts[t]["tp"] += tp_t
            text_counts[t]["fp"] += sum(p_txt.values()) - tp_t
            text_counts[t]["fn"] += sum(g_txt.values()) - tp_t

            # Attribute missed gold pairs (FN)
            for ty, a, b in gold_links:
                if ty != t:
                    continue
                key = (a["s"], a["e"], b["s"], b["e"])
                if key in p_exact:
                    continue
                has_a = (a["s"], a["e"], a["label"]) in pred_span_set
                has_b = (b["s"], b["e"], b["label"]) in pred_span_set
                if has_a and has_b:
                    reason = "linker_diff"
                elif (has_a or pred_span_ov(a)) and (has_b or pred_span_ov(b)):
                    reason = "span_boundary_shift"
                elif not pred_span_ov(a) and not pred_span_ov(b):
                    reason = "m1_missed_both"
                elif not pred_span_ov(a):
                    reason = "m1_missed_a"
                else:
                    reason = "m1_missed_b"
                fn_reasons[t][reason] += 1
                if len(fn_samples[t]) < 5:
                    fn_samples[t].append({"pid": r["pid"], "a": text[a["s"]:a["e"]], "b": text[b["s"]:b["e"]],
                                          "reason": reason, "text": text[:180]})

            for ty, a, b in pred_links:
                if ty != t:
                    continue
                key = (a["s"], a["e"], b["s"], b["e"])
                if key not in g_exact and len(fp_samples[t]) < 5:
                    fp_samples[t].append({"pid": r["pid"], "a": text[a["s"]:a["e"]], "b": text[b["s"]:b["e"]],
                                          "text": text[:180]})

        for ty, a, b in pred_links:
            pair_obj = {
                "sid": sid, "pid": r["pid"], "type": ty, "text": text,
                "a": text[a["s"]:a["e"]], "b": text[b["s"]:b["e"]],
                "a_span": (a["s"], a["e"]), "b_span": (b["s"], b["e"]),
                "marked": F.mark(text, (a["s"], a["e"]), (b["s"], b["e"])),
            }
            by_paper[r["pid"]].append(pair_obj)
            all_pred_pairs.append(pair_obj)

    # Run Model 2 per paper (so DATASET-METRIC paper context matches production)
    for pid, plist in by_paper.items():
        checker(plist)

    label_dist = {t: dict(Counter(p["label"] for p in all_pred_pairs if p["type"] == t)) for t in PAIR_TYPES}
    label_total = dict(Counter(p["label"] for p in all_pred_pairs))

    exact_res = {t: prf(exact_counts[t]["tp"], exact_counts[t]["fp"], exact_counts[t]["fn"]) for t in PAIR_TYPES}
    text_res = {t: prf(text_counts[t]["tp"], text_counts[t]["fp"], text_counts[t]["fn"]) for t in PAIR_TYPES}

    tot_e = prf(sum(exact_counts[t]["tp"] for t in PAIR_TYPES),
                sum(exact_counts[t]["fp"] for t in PAIR_TYPES),
                sum(exact_counts[t]["fn"] for t in PAIR_TYPES))
    tot_t = prf(sum(text_counts[t]["tp"] for t in PAIR_TYPES),
                sum(text_counts[t]["fp"] for t in PAIR_TYPES),
                sum(text_counts[t]["fn"] for t in PAIR_TYPES))

    report = {
        "split": args.split,
        "n_papers": len({r["pid"] for r in rows}),
        "n_sentences": len(rows),
        "exact_span": {"overall_micro": tot_e, "by_type": exact_res},
        "text_match": {"overall_micro": tot_t, "by_type": text_res},
        "fn_reasons": {t: dict(fn_reasons[t]) for t in PAIR_TYPES},
        "predicted_labels": {"total": label_total, "by_type": label_dist},
        "samples": {"fn": dict(fn_samples), "fp": dict(fp_samples)},
    }

    print(f"=== Pair Linking Benchmark ({args.split}: {report['n_papers']} papers, {report['n_sentences']} sentences) ===")
    print("\n[Exact Span Match]")
    print(f"{'Pair Type':<18} {'Gold':>6} {'Pred':>6} {'TP':>6} {'Prec':>8} {'Rec':>8} {'F1':>8}")
    for t in PAIR_TYPES:
        m = exact_res[t]
        print(f"{t:<18} {m['gold']:>6} {m['pred']:>6} {m['tp']:>6} {m['precision']:>8.4f} {m['recall']:>8.4f} {m['f1']:>8.4f}")
    print(f"{'OVERALL (micro)':<18} {tot_e['gold']:>6} {tot_e['pred']:>6} {tot_e['tp']:>6} {tot_e['precision']:>8.4f} {tot_e['recall']:>8.4f} {tot_e['f1']:>8.4f}")

    print("\n[Text Match (case/space-insensitive)]")
    print(f"{'Pair Type':<18} {'Gold':>6} {'Pred':>6} {'TP':>6} {'Prec':>8} {'Rec':>8} {'F1':>8}")
    for t in PAIR_TYPES:
        m = text_res[t]
        print(f"{t:<18} {m['gold']:>6} {m['pred']:>6} {m['tp']:>6} {m['precision']:>8.4f} {m['recall']:>8.4f} {m['f1']:>8.4f}")
    print(f"{'OVERALL (micro)':<18} {tot_t['gold']:>6} {tot_t['pred']:>6} {tot_t['tp']:>6} {tot_t['precision']:>8.4f} {tot_t['recall']:>8.4f} {tot_t['f1']:>8.4f}")

    print("\n[Missed Gold Pairs Attribution (FN)]")
    for t in PAIR_TYPES:
        print(f"  {t:<18}: {dict(fn_reasons[t])}")

    print("\n[Model 2 Label Distribution on Predicted Pairs]")
    print(f"{'Pair Type':<18} {'COMPAT':>8} {'UNUSUAL':>8} {'INCOMP':>8} {'UNKNOWN':>8}")
    for t in PAIR_TYPES:
        d = label_dist[t]
        print(f"{t:<18} {d.get('COMPATIBLE',0):>8} {d.get('UNUSUAL',0):>8} {d.get('INCOMPATIBLE',0):>8} {d.get('UNKNOWN',0):>8}")
    print(f"{'TOTAL':<18} {label_total.get('COMPATIBLE',0):>8} {label_total.get('UNUSUAL',0):>8} {label_total.get('INCOMPATIBLE',0):>8} {label_total.get('UNKNOWN',0):>8}")

    out_path = Path(args.out) if args.out else ROOT / "research" / "consistency_v2" / "runs" / f"linking_{args.split}.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved full report -> {out_path}")


if __name__ == "__main__":
    main()
