"""Score a layout model on the shared block-level protocol (see pglayoutnet/evaluation.py).

Usage:
    # sanity checks (should be ~1.0)
    python research/layoutnet/scripts/evaluate.py --format gt --name sanity_gt
    python research/layoutnet/scripts/evaluate.py --format gt_boxes --name sanity_gt_boxes
    # models
    python research/layoutnet/scripts/evaluate.py --format yolo  --pred <b1_test_predictions.jsonl.gz> --name B1_yolo26s
    python research/layoutnet/scripts/evaluate.py --format words --pred <b2_test_predictions.jsonl.gz> --name B2_layoutlmv3
    # comparison table of every report in the output folder
    python research/layoutnet/scripts/evaluate.py --compare
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pglayoutnet import CLASS_NAMES  # noqa: E402
from pglayoutnet.evaluation import evaluate, read_jsonl  # noqa: E402


def save_confusion_png(matrix, title, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    norm = matrix / np.maximum(matrix.sum(axis=1, keepdims=True), 1)
    fig, ax = plt.subplots(figsize=(10, 8.5))
    im = ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
    cols = CLASS_NAMES + ["(none)"]
    ax.set_xticks(range(len(cols)), cols, rotation=60, ha="right")
    ax.set_yticks(range(len(CLASS_NAMES)), CLASS_NAMES)
    ax.set_xlabel("predicted")
    ax.set_ylabel("ground truth")
    ax.set_title(title)
    for i in range(norm.shape[0]):
        for j in range(norm.shape[1]):
            if matrix[i, j]:
                ax.text(j, i, f"{norm[i, j]:.2f}", ha="center", va="center", fontsize=7,
                        color="white" if norm[i, j] > 0.5 else "black")
    fig.colorbar(im, fraction=0.046)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def print_report(name, rep):
    b, w = rep["block_level"], rep["word_level"]
    print(f"\n== {name}  ({rep['pages']} pages, {b['n']} units, missed {b['missed']})")
    print(f"block macro-F1 (no ignore): {b['macro_f1']:.4f} | block acc {b['accuracy']:.4f} | "
          f"word macro-F1 {w['macro_f1']:.4f}")
    print(f"{'class':18s} {'P':>7s} {'R':>7s} {'F1':>7s} {'support':>8s}")
    for c in CLASS_NAMES:
        r = b[c]
        print(f"{c:18s} {r['precision']:7.3f} {r['recall']:7.3f} {r['f1']:7.3f} {r['support']:8d}")
    for k, v in rep["by_unit_kind"].items():
        print(f"  {k:7s} units: macro-F1 {v['macro_f1']:.4f} (n={v['n']}, missed {v['missed']})")
    for g, v in rep["by_page_group"].items():
        print(f"  page {g:7s}: macro-F1 {v['macro_f1']:.4f} (n={v['n']})")


def compare(out_dir):
    reports = sorted(Path(out_dir).glob("*/report.json"))
    rows = [(p.parent.name, json.loads(p.read_text())) for p in reports]
    head = "| model | block macro-F1 | word macro-F1 | text F1 | visual F1 | " + \
           " | ".join(CLASS_NAMES) + " |"
    lines = [head, "|" + "---|" * (5 + len(CLASS_NAMES))]
    for name, r in rows:
        b = r["block_level"]
        lines.append(f"| {name} | {b['macro_f1']:.3f} | {r['word_level']['macro_f1']:.3f} | "
                     f"{r['by_unit_kind']['text']['macro_f1']:.3f} | {r['by_unit_kind']['visual']['macro_f1']:.3f} | "
                     + " | ".join(f"{b[c]['f1']:.3f}" for c in CLASS_NAMES) + " |")
    table = "\n".join(lines)
    (Path(out_dir) / "comparison.md").write_text(table + "\n", encoding="utf-8")
    print(table)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="research/layoutnet/outputs/data_v1/test.jsonl.gz")
    ap.add_argument("--pred", help="predictions JSONL(.gz)")
    ap.add_argument("--format", choices=["yolo", "words", "blocks", "gt", "gt_boxes"])
    ap.add_argument("--name", help="model name for the report folder")
    ap.add_argument("--score_thr", type=float, default=0.25, help="detector confidence threshold")
    ap.add_argument("--out_dir", default="research/layoutnet/outputs/eval")
    ap.add_argument("--compare", action="store_true", help="only print the comparison table")
    args = ap.parse_args()

    if args.compare:
        compare(args.out_dir)
        return
    if not args.format or not args.name:
        ap.error("--format and --name are required")
    records = read_jsonl(args.data)
    preds = read_jsonl(args.pred) if args.pred else []
    report, cm = evaluate(records, preds, args.format, args.score_thr)
    report.update({"name": args.name, "data": args.data, "pred": args.pred, "score_thr": args.score_thr})

    out = Path(args.out_dir) / args.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (out / "confusion.json").write_text(json.dumps(cm.tolist()), encoding="utf-8")
    save_confusion_png(cm, f"{args.name} — block-level confusion (row-normalised)", out / "confusion.png")
    print_report(args.name, report)
    print(f"\nsaved to {out}")


if __name__ == "__main__":
    main()
