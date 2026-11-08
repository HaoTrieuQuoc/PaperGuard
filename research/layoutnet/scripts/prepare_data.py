"""Parse every labeled page from its source PDF and align Roboflow labels to words/regions.

Output (one gzipped JSONL per split, one record per page) feeds LayoutLMv3 / PGLayoutNet and
the shared block-level evaluator.

Usage:
    python research/layoutnet/scripts/prepare_data.py --dataset research/datasets/Dataset_800 --pdf_dir research/datasets/LNCS_Springer \
        --out_dir research/layoutnet/outputs/data_v1
"""

import argparse
import collections
import csv
import gzip
import json
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pglayoutnet import CLASS_NAMES, NO_LABEL  # noqa: E402
from pglayoutnet.align import assign_regions, assign_words, build_blocks, read_yolo_labels  # noqa: E402

PAGE_RE = re.compile(r"_p(\d+)_jpg\.rf\.")


def _r(v):
    return round(float(v), 2)


def process_paper(job):
    """Parse all labeled pages of one paper. Runs in a worker process."""
    import fitz

    from pglayoutnet.pdf_parser import parse_page

    paper, pdf_path, dataset, pages = job
    records, stats = [], collections.Counter()
    with fitz.open(pdf_path) as doc:
        for split, file_name, img_w, img_h in pages:
            page_no = int(PAGE_RE.search(file_name).group(1))
            page = doc[page_no - 1]
            parsed = parse_page(page)
            pw, ph = parsed["width"], parsed["height"]
            label_path = Path(dataset) / "labels" / split / (Path(file_name).stem + ".txt")
            gt = read_yolo_labels(label_path, pw, ph)
            gt_boxes = [b for _, b in gt]
            gt_labels = [c for c, _ in gt]

            words = parsed["words"]
            w_labels, w_gt = assign_words([w["bbox"] for w in words], gt_boxes, gt_labels)
            region_boxes = [rg["bbox"] for rg in parsed["regions"]]
            r_labels, r_iou = assign_regions(region_boxes, gt_boxes, gt_labels)
            blocks = build_blocks(words, w_labels)

            fonts = sorted({w["font"] for w in words})
            font_idx = {f: i for i, f in enumerate(fonts)}
            words_per_gt = np.bincount(w_gt[w_gt >= 0], minlength=len(gt)) if len(gt) else []

            records.append({
                "id": Path(file_name).stem,
                "paper": paper,
                "page": page_no,
                "split": split,
                "image": f"images/{split}/{file_name}",
                "image_size": [img_w, img_h],
                "page_size": [_r(pw), _r(ph)],
                "words": [w["text"] for w in words],
                "bboxes": [[_r(v) for v in w["bbox"]] for w in words],
                "block_ids": [w["block"] for w in words],
                "line_ids": [w["line"] for w in words],
                "font_size": [_r(w["size"]) for w in words],
                "bold": [int(w["bold"]) for w in words],
                "italic": [int(w["italic"]) for w in words],
                "font_id": [font_idx[w["font"]] for w in words],
                "fonts": fonts,
                "word_labels": [int(l) for l in w_labels],
                "blocks": [{"bbox": [_r(v) for v in b["bbox"]], "word_ids": b["word_ids"],
                            "label": b["label"], "purity": round(b["purity"], 3)} for b in blocks],
                "regions": [{"bbox": [_r(v) for v in rg["bbox"]], "label": int(rl), "iou": round(float(ri), 3),
                             "n_img": rg["n_img"], "n_path": rg["n_path"], "n_thin": rg["n_thin"],
                             "n_fillbox": rg["n_fillbox"]}
                            for rg, rl, ri in zip(parsed["regions"], r_labels, r_iou)],
                "gt": [{"label": c, "bbox": [_r(v) for v in b], "n_words": int(words_per_gt[k])}
                       for k, (c, b) in enumerate(gt)],
            })

            stats["pages"] += 1
            stats["words"] += len(words)
            stats["words_labeled"] += int((w_labels != NO_LABEL).sum())
            stats["blocks"] += len(blocks)
            stats["blocks_pure"] += sum(b["purity"] >= 0.9 for b in blocks)
            stats["regions"] += len(parsed["regions"])
            stats["regions_labeled"] += int((r_labels != NO_LABEL).sum())
            if len(words) < 50:
                stats["pages_lt50_words"] += 1
            for k, (c, _) in enumerate(gt):
                stats[f"gt::{c}"] += 1
                if words_per_gt[k] == 0:
                    stats[f"gt_no_words::{c}"] += 1
            for l in w_labels:
                stats[f"word_label::{int(l)}"] += 1
    return records, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="research/datasets/Dataset_800")
    ap.add_argument("--pdf_dir", default="research/datasets/LNCS_Springer")
    ap.add_argument("--out_dir", default="research/layoutnet/outputs/data_v1")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--limit_papers", type=int, default=0, help="debug: only N papers")
    args = ap.parse_args()

    dataset = Path(args.dataset)
    by_paper = collections.defaultdict(list)
    with open(dataset / "split_manifest.csv", newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            by_paper[row["paper_id"]].append(
                (row["split"], row["file_name"], int(row["width"]), int(row["height"])))
    papers = sorted(by_paper)
    if args.limit_papers:
        papers = papers[: args.limit_papers]
    jobs = [(p, str(Path(args.pdf_dir) / f"{p}.pdf"), str(dataset), by_paper[p]) for p in papers]

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    writers = {s: gzip.open(out / f"{s}.jsonl.gz", "wt", encoding="utf-8") for s in ("train", "val", "test")}
    split_stats = collections.defaultdict(collections.Counter)
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for i, (records, stats) in enumerate(ex.map(process_paper, jobs, chunksize=4), 1):
            for rec in records:
                writers[rec["split"]].write(json.dumps(rec, ensure_ascii=False) + "\n")
            split_stats[records[0]["split"]].update(stats)
            if i % 100 == 0:
                print(f"{i}/{len(jobs)} papers, {time.time() - t0:.0f}s", flush=True)
    for w in writers.values():
        w.close()

    summary = {"classes": CLASS_NAMES, "seconds": round(time.time() - t0, 1), "splits": {}}
    for split, st in split_stats.items():
        per_class = {}
        for c, name in enumerate(CLASS_NAMES):
            n_gt = st[f"gt::{c}"]
            per_class[name] = {
                "gt_boxes": n_gt,
                "gt_boxes_without_words": st[f"gt_no_words::{c}"],
                "words": st[f"word_label::{c}"],
            }
        summary["splits"][split] = {
            "pages": st["pages"],
            "pages_lt50_words": st["pages_lt50_words"],
            "words": st["words"],
            "word_label_coverage": round(st["words_labeled"] / max(st["words"], 1), 4),
            "blocks": st["blocks"],
            "block_purity_ge_0.9": round(st["blocks_pure"] / max(st["blocks"], 1), 4),
            "regions": st["regions"],
            "regions_matched_iou_0.5": st["regions_labeled"],
            "per_class": per_class,
        }
    (out / "labels.json").write_text(json.dumps(CLASS_NAMES, indent=2), encoding="utf-8")
    (out / "prepare_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
