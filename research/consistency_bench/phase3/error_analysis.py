"""Phase 3A error analysis of the 41 Test_Matcher v2 cases that are not a success at baseline 7302f59.

  python error_analysis.py [cases_raw.jsonl] [--current results/p3_full/testmatcher_v2.json] [--out error_analysis.csv]

cases_raw.jsonl (collect_cases.py) gives the measured facts per case (sentence, other side, results, anchor trace
reasons, tables holding the other value with their semantic roles). DIAG below is the diagnosis written by hand after
reading each sentence, its table and its trace (one or several root causes per case: they overlap).

Root-cause codes:
  multi_value       several related numbers in the sentence (from-to, vs, respectively, value+name pairs)
  value_context     the number cannot be tied to its row/column context (method / dataset / metric / condition)
  table_alignment   the right table / row / column exists but is not chosen (variants, twins, cross-table)
  candidate_gen     no candidate row is built or found (name not recognised, sub-table reference, line break)
  missing_context   the method, dataset or metric is not stated in the sentence (another sentence, "our network")
  semantic_role     a wrong Phase 2 role (column / row) on the involved table
  table_structure   the table reading lost headers / row labels
  parsing           sentence split wrongly (fragment) by the document layer
  numeric           wrong numerical comparison (bound, tolerance)
  text_text         the pair is text-text and needs a direct sentence-sentence comparison
  annotation        the case itself is doubtful (unrelated sentence, different metric)
  other
"""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent

# case -> (root causes, failing stage, required capability, diagnosis confidence, note)
DIAG = {
    "TM2-001": ("multi_value;table_structure;semantic_role", "table_reading+alignment",
                "progression 'starts with x ... boosted to y and z, respectively'; headers of Tables 3/4 read empty",
                "medium", "Tab. 3 has no header text; 'SCCAN (ICCV’23)' row wrongly read as a configuration"),
    "TM2-002": ("multi_value;table_alignment;candidate_gen", "alignment",
                "vs mapping + choosing one of three '3D-LLM(...)' variant rows ('same tuning dataset')", "high",
                "'Tab. 4a' only matches with CANDIDATE_FIXES (off); 28.98 is now aligned by the frame, 19.21 is not"),
    "TM2-003": ("semantic_role;missing_context;multi_value", "semantic_roles+context",
                "condition 'U-Bend case' / 'CNN surrogate' as row/column context", "medium",
                "row 'DB + CNN' wrongly classified as a training configuration (CONFIG_RE)"),
    "TM2-004": ("multi_value;value_context;table_alignment", "context_guard",
                "'ours 46.1% compared to 44.0% (GLIP)' with the row 'GLIP-T [18] O+GoldG+Cap4M'", "high",
                "variant guard fires; GLIP vs GLIP-T naming"),
    "TM2-005": ("text_text;annotation;multi_value", "verification",
                "text-text comparison; the paper calls COCO AP 'mAP' while its table's mAP is the mean over datasets",
                "high", "terminology clash: correct to keep COCO AP and aggregate mAP apart"),
    "TM2-006": ("missing_context;multi_value", "context",
                "from-to where the method is 'the same network using our features' (no row name)", "medium", ""),
    "TM2-007": ("multi_value;missing_context", "frame+context",
                "pairs per metric 'x vs y in METEOR, ...'; second side is 'previous benchmarks'", "high", ""),
    "TM2-009": ("multi_value;table_structure;text_text", "table_reading+frame",
                "per-clause metric (standard vs certified UAP accuracy); table rows without labels", "medium",
                "the edited value is in a text-text pair; row labels of Table 2 are empty"),
    "TM2-010": ("multi_value;table_alignment", "alignment",
                "'53.2 for box AP and 46.9 for mask AP' + row variant chosen by pre-training data", "high",
                "several 'ViC-MAE ...' rows differ by pre-training data"),
    "TM2-011": ("missing_context;semantic_role", "context",
                "dataset alias Imagenet-1k = IN1K; column roles unknown", "medium", ""),
    "TM2-012": ("text_text;multi_value", "verification",
                "text-text from-to comparison (both sentences 0.858 -> 0.903)", "high", ""),
    "TM2-013": ("missing_context;multi_value", "context",
                "from-to where the method is 'the vanilla model design'", "medium", ""),
    "TM2-014": ("annotation", "ground_truth",
                "none: the case sentence is a contribution list unrelated to 0.34%", "high",
                "0.34% is a relative cost, no table cell"),
    "TM2-016": ("multi_value;missing_context;text_text", "frame+context",
                "'62.5, 45.9, and 53.6 respectively' with the models named in the previous sentence", "high",
                "model inheritance across sentences is outside the Phase 3 boundary"),
    "TM2-017": ("multi_value;table_alignment", "frame+alignment",
                "three-way 'x vs y vs z' mapped to backbone variants", "high", ""),
    "TM2-018": ("missing_context;text_text", "context",
                "method described in words ('considering all attributes' = an ablation row)", "medium", ""),
    "TM2-020": ("multi_value;table_alignment", "alignment",
                "each value of the list in a different table (Table 3 JD, Table 4 DailyDialog)", "medium",
                "the lexicon reads 'DailyDialog' as a row name of Table 4"),
    "TM2-021": ("annotation;multi_value", "ground_truth",
                "none: the pair compares an F1 value (Gradable 0.78) with a Kappa value (0.78)", "high", ""),
    "TM2-022": ("candidate_gen", "candidate_generation",
                "build the DGL row of Table 2 (only Table 1's DGL is a candidate)", "medium", ""),
    "TM2-023": ("parsing;semantic_role;table_alignment", "parsing",
                "sentence fragment '44.75% of prior-art FSKD-D) and 79.02% on AwA.'; Base/Novel twins", "high",
                "row 'OpenKD +T' wrongly read as a configuration"),
    "TM2-027": ("text_text;missing_context", "verification",
                "text-text 'average accuracy of 95.70%' (human evaluators)", "medium", ""),
    "TM2-028": ("parsing", "parsing", "sentence fragment '53.2%), it can not handle ...'", "high", ""),
    "TM2-029": ("multi_value;table_alignment;missing_context", "alignment",
                "'20.43% vs 16.1% of AUC' without dataset (3 datasets x Closed/Open)", "medium", ""),
    "TM2-030": ("parsing;multi_value", "parsing+anchor",
                "split at 'w/ Aug.' cuts 'MAE 88.5 vs. our 1p-frac'; anchor pins 88.5 to the 1p-frac row", "high",
                "false alarm of the baseline anchor, unchanged"),
    "TM2-032": ("missing_context;table_alignment", "context",
                "'our proposed network' = one of GLNet-W32 / GLNet-W48", "medium", ""),
    "TM2-034": ("multi_value;text_text", "frame",
                "'0.3489, 0.4932, and 0.5206 on each dataset' = implicit respectively over dataset columns", "high", ""),
    "TM2-035": ("multi_value;value_context", "frame+alignment",
                "'(451.9 versus 606.9) on 16-Lines' vs + condition column", "high", ""),
    "TM2-036": ("multi_value", "frame", "metric-per-value list 'Balanced Accuracy of 0.775, an MCC of 0.575, ...'",
                "high", ""),
    "TM2-037": ("multi_value;other", "frame", "values read from figures in parentheses, not tables", "medium", ""),
    "TM2-038": ("multi_value;table_structure", "frame+table_reading",
                "'AM and AMT ... 82.5 and 82.8, respectively'; Table 1 header 'Baseline'", "medium", ""),
    "TM2-039": ("parsing;multi_value", "parsing", "fragment 'SATSR in ADvTexture are 42.2 and 47.7, respectively).'",
                "high", ""),
    "TM2-040": ("numeric", "verification", "bound claim 'always greater than 0.95' (not an equality)", "high",
                "silent is the right outcome for an equality benchmark"),
    "TM2-041": ("multi_value;value_context", "frame",
                "two from-to pairs with conditions (OCR, SD+OCR) and 'on average' (Avg row)", "high", ""),
    "TM2-042": ("candidate_gen", "candidate_generation", "name broken at a line end 'MNv4- Conv-M'", "high",
                "fixed by CANDIDATE_FIXES, which stays off (+3 clean-paper findings)"),
    "TM2-043": ("value_context", "context", "experiment condition 'when α equals 0.1' -> row 'α = ...'", "medium", ""),
    "TM2-044": ("multi_value;missing_context;text_text", "frame+context",
                "two from-to with their metrics (SM, CIDEr-R); method not named", "medium", ""),
    "TM2-045": ("multi_value;table_alignment", "alignment",
                "respectively MNIST/CIFAR-10/Shakespeare (now parsed); columns MNIST(MLP)/(CNN) and α-variant rows",
                "high", "frame maps names correctly; the table leaves 2 candidates per value"),
    "TM2-046": ("multi_value;semantic_role", "alignment", "one-letter metric 'B' + respectively CUB/SUN", "high",
                "resolved by Phase 2b (verified)"),
    "TM2-047": ("table_structure", "table_reading", "empty column header of the accuracy column", "medium", ""),
    "TM2-048": ("multi_value;value_context", "frame+context_guard",
                "metric-per-value 'IoU of 35.3% and an mIoU of 24.8%' + category qualifier", "medium", ""),
    "TM2-049": ("multi_value;table_alignment", "anchor",
                "'2.46 for CIFAR and 6.69 for FFHQ' with 'B-TTDM with DDPM-IP' = row '+ B-TTDM'", "high",
                "baseline false alarm: anchor pins to the plain DDPM-IP row"),
}

EXPECT = {"A": "finding pairing the edited sentence value with the table cell",
          "B": "finding pairing the sentence value with the edited table cell",
          "C": "sentence value verified against its cell, no finding",
          "D": "finding pairing the edited sentence value with the other sentence's value",
          "E": "both sentences consistent: no finding (verification optional)"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw", nargs="?", default=str(HERE / "cases_raw.jsonl"))
    ap.add_argument("--current", default=str(HERE.parent / "results" / "p3_full" / "testmatcher_v2.json"))
    ap.add_argument("--phase4", default=str(HERE.parent / "results" / "p4_refine" / "testmatcher_v2.json"))
    ap.add_argument("--out", default=str(HERE / "error_analysis.csv"))
    a = ap.parse_args()
    cur = {}
    if Path(a.current).exists():
        cur = {r["id"]: r["result"] for r in json.load(open(a.current))}
    p4 = {r["id"]: r["result"] for r in json.load(open(a.phase4))} if Path(a.phase4).exists() else {}
    rows = []
    for l in open(a.raw, encoding="utf-8"):
        d = json.loads(l)
        causes, stage, need, conf, note = DIAG[d["case_id"]]
        tab = d["tables_with_other_value"][0] if d["tables_with_other_value"] else None
        rel = (f"{tab['label']}: row '{tab['cells'][0]['row_label']}' ({tab['cells'][0]['row_role']}), column "
               f"'{' / '.join(tab['cells'][0]['col_header'])}' ({tab['cells'][0]['col_role']})") if tab else ""
        rows.append({
            "case_id": d["case_id"], "paper_id": d["paper_id"], "bucket": d["bucket"], "comparison": d["comparison"],
            "label": d["label"], "original_sentence": d["sentence"], "other_sentence": d["other_sentence"] or "",
            "value": d["value"], "other_value": d["other_value"], "relevant_table": rel,
            "expected_behavior": EXPECT[d["bucket"]],
            "actual_behavior": f"baseline: {d['baseline_result']}; Phase 2b: {d['current_result']}; "
                               f"Phase 3: {cur.get(d['case_id'], 'n/a')}; Phase 4: {p4.get(d['case_id'], 'n/a')}; anchor trace: "
                               f"{','.join(dict.fromkeys(d['trace_reasons'])) or 'none'}",
            "root_cause": causes, "failing_pipeline_stage": stage, "required_capability": need,
            "phase4_result": p4.get(d["case_id"], "n/a"),
            "confidence_in_diagnosis": conf, "multi_value_sentence": "multi_value" in causes.split(";"),
            "n_numbers_in_sentence": d["n_numbers"], "note": note})
    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    c = Counter(x for r in rows for x in r["root_cause"].split(";"))
    print(f"{len(rows)} cases; root causes (overlapping): {dict(c.most_common())}")
    print(f"multi-value sentences: {sum(r['multi_value_sentence'] for r in rows)}; anchor trace list/ambiguous/from_to: "
          f"{sum(1 for l in open(a.raw, encoding='utf-8') if set(json.loads(l)['trace_reasons']) & {'list_ambiguous', 'ambiguous_cell', 'from_to'})}")
    print("single cause:", sum(1 for r in rows if ";" not in r["root_cause"]), "| several:",
          sum(1 for r in rows if ";" in r["root_cause"]))


if __name__ == "__main__":
    main()
