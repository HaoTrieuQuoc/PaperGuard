"""Proposed header / row roles for the tables of the Test_Matcher v2 papers (AI-assisted, to be reviewed by a human).

  python make_header_roles.py <testset_dir> <ir_dir> <pdf_dir> [--out-dir .]

Writes
  header_roles.jsonl   one line per table column: the proposed role, dataset, metric, inheritance source,
                       confidence, explanation, review_status = "pending"
  row_roles.jsonl      one line per table row (same idea, for rows)
  header_review.md     the columns grouped for review (low confidence, multi-level, aggregate, ambiguous
                       dataset/metric, training configuration, unknown)
  header_review.csv    the same columns as a sheet: fill human_role / human_dataset / human_metric / review_status

These are PREDICTIONS of table_semantics.annotate, not ground truth. A line becomes ground truth only after a reviewer
sets review_status to "approved" or "corrected" (with the human_* fields).
"""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[3] / "platform" / "backend" / "src"
sys.path.insert(0, str(BACKEND))
from paperguard.consistency import tables as T                     # noqa: E402
from paperguard.consistency.document import words_from_pdf          # noqa: E402
from paperguard.consistency.table_semantics import annotate         # noqa: E402

GROUPS = [("low_confidence", "Độ tin cậy thấp (< 0.7)"), ("multi_level", "Tiêu đề nhiều tầng"),
          ("aggregate_metric", "Cột tổng hợp (mean / mAP / Avg)"),
          ("ambiguous", "Dataset / metric mơ hồ (unresolved)"),
          ("training_configuration", "Cột cấu hình huấn luyện"), ("unknown_role", "Vai trò chưa biết")]
CSV_KEYS = ["paper_id", "split", "review_sample", "table_label", "column_id", "original_header", "predicted_role", "predicted_dataset",
            "predicted_metric", "inheritance_source", "confidence", "flags", "explanation", "review_status",
            "human_role", "human_dataset", "human_metric", "review_note"]


def _src(f):
    return f.source.kind if f.source else None


SEED = 7
N_REVIEW_TABLES = 60          # review sample: 30 tables of dev papers, 30 of held-out papers


def split_of(pid: str) -> str:
    """Document-level split, fixed: a paper is all dev or all held-out (sha1 of the id, not random state)."""
    import hashlib
    return "heldout" if int(hashlib.sha1(f"{SEED}:{pid}".encode()).hexdigest(), 16) % 2 else "dev"


def review_sample(cols):
    """~N_REVIEW_TABLES tables to review first, half per split, tables with numeric headers preferred, seeded."""
    import random
    rnd = random.Random(SEED)
    tables = {}
    for c in cols:
        tables.setdefault((c["paper_id"], c["table_id"]), []).append(c)
    pick = set()
    for sp in ("dev", "heldout"):
        ts = sorted(k for k, v in tables.items() if v[0]["split"] == sp and any(x["original_header"].strip() for x in v))
        rnd.shuffle(ts)
        pick |= set(ts[:N_REVIEW_TABLES // 2])
    return pick


def collect(testset, ir_dir, pdf_dir):
    pids = sorted({json.loads(l)["paper_id"] for l in open(Path(testset) / "gt.jsonl", encoding="utf-8")})
    cols, rows = [], []
    for pid in pids:
        ir = json.load(open(Path(ir_dir) / f"{pid}.json", encoding="utf-8"))
        pdf = str(Path(pdf_dir) / f"{pid}.pdf")
        for t in T.build_tables(ir, words_from_pdf(pdf), pdf):
            rec = annotate(t, document_id=pid)
            for c in rec.columns:
                inh = sorted({_src(f) for f in (c.dataset, c.metric, c.aggregation) if f.status == "inherited"} - {None})
                cols.append({
                    "paper_id": pid, "split": split_of(pid), "table_id": t.table_id, "table_label": t.label, "page": t.page,
                    "caption": t.caption[:200], "column_id": c.column_id, "original_header": c.original_header,
                    "header_path": c.header_path, "predicted_role": c.role,
                    "predicted_dataset": c.dataset.value, "dataset_status": c.dataset.status,
                    "predicted_metric": c.metric.value, "metric_status": c.metric.status,
                    "aggregation": c.aggregation.value, "aliases": c.aliases,
                    "inheritance_source": inh, "confidence": round(c.confidence, 2), "explanation": c.explanation,
                    "flags": c.flags, "review_status": "pending",
                    "human_role": None, "human_dataset": None, "human_metric": None, "review_note": None})
            for r in rec.rows:
                rows.append({
                    "paper_id": pid, "table_id": t.table_id, "row_id": r.row_id, "label": r.label,
                    "predicted_role": r.role, "model": r.model.value, "model_status": r.model.status,
                    "model_variant": r.model_variant.value, "training_configuration": r.training_configuration.value,
                    "evaluation_dataset": r.evaluation_dataset.value, "condition": r.condition.value,
                    "confidence": round(r.confidence, 2), "explanation": r.explanation, "flags": r.flags,
                    "review_status": "pending", "human_role": None, "review_note": None})
        print(pid, len(cols), file=sys.stderr)
    pick = review_sample(cols)
    for c in cols:
        c["review_sample"] = (c["paper_id"], c["table_id"]) in pick
    return pids, cols, rows


def in_group(c, g):
    if g == "ambiguous":
        return "unresolved" in (c["dataset_status"], c["metric_status"]) and c["predicted_role"] in (
            "evaluation_dataset", "metric", "aggregate_metric")
    if g in ("training_configuration", "aggregate_metric"):
        return c["predicted_role"] == g
    return g in c["flags"]


def write(out: Path, pids, cols, rows):
    with open(out / "header_roles.jsonl", "w", encoding="utf-8") as f:
        for c in cols:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    with open(out / "row_roles.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(out / "header_review.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, CSV_KEYS, extrasaction="ignore")
        w.writeheader()
        for c in cols:
            w.writerow({k: (json.dumps(c[k], ensure_ascii=False) if isinstance(c[k], list) else c[k]) for k in CSV_KEYS})
    n_tables = len({(c["paper_id"], c["table_id"]) for c in cols})
    lines = ["# Header roles pilot: bản đề xuất cần người rà", "",
             "**Đây là dự đoán của `table_semantics.annotate`, CHƯA phải ground truth.** Rà trong `header_review.csv` "
             "(điền `human_role`, `human_dataset`, `human_metric`; `review_status` = approved / corrected / skip).", "",
             f"{len(pids)} bài, {n_tables} bảng, {len(cols)} cột, {len(rows)} hàng.", "",
             f"Chia theo bài (cố định, seed {SEED}): dev {sum(1 for p in pids if split_of(p) == 'dev')} bài, "
             f"held-out {sum(1 for p in pids if split_of(p) == 'heldout')} bài. Mẫu rà trước "
             f"(`review_sample = true`): {len({(c['paper_id'], c['table_id']) for c in cols if c['review_sample']})} bảng, "
             f"{sum(c['review_sample'] for c in cols)} cột. Accuracy chỉ đo trên **held-out đã được người duyệt**.", "",
             "Vai trò cột (dự đoán): " + ", ".join(f"{k} {v}" for k, v in
                                                   Counter(c['predicted_role'] for c in cols).most_common()), "",
             "Vai trò hàng (dự đoán): " + ", ".join(f"{k} {v}" for k, v in
                                                   Counter(r['predicted_role'] for r in rows).most_common()), ""]
    for g, title in GROUPS:
        sel = [c for c in cols if in_group(c, g)]
        lines += [f"## {title} ({len(sel)})", "",
                  "| bài | bảng | cột | tiêu đề | vai trò | dataset | metric | tin cậy | lý do |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for c in sel:
            lines.append(f"| {c['paper_id']} | {c['table_label']} | {c['column_id'].split(':')[-1]} | "
                         f"{c['original_header'].replace('|', '/')} | {c['predicted_role']} | "
                         f"{c['predicted_dataset'] or c['dataset_status']} | {c['predicted_metric'] or c['metric_status']} | "
                         f"{c['confidence']} | {c['explanation'].replace('|', '/')} |")
        lines.append("")
    (out / "header_review.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(pids)} papers, {n_tables} tables, {len(cols)} columns, {len(rows)} rows")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("testset")
    ap.add_argument("ir_dir")
    ap.add_argument("pdf_dir")
    ap.add_argument("--out-dir", default=str(Path(__file__).parent))
    a = ap.parse_args()
    write(Path(a.out_dir), *collect(a.testset, a.ir_dir, a.pdf_dir))


if __name__ == "__main__":
    main()
