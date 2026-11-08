"""Audit the YOLO-format PaperGuard dataset and match images to source PDFs.

Usage:
    python research/layoutnet/scripts/audit_dataset.py --dataset research/datasets/Dataset_800 --pdf_dir research/datasets/LNCS_Springer
"""

import argparse
import collections
import json
import re
from pathlib import Path

from PIL import Image

# Roboflow export name: <hash>_<doi-prefix>_<article>_p<page>_jpg.rf.<hash>.jpg
NAME_RE = re.compile(r"^(?:[0-9a-f]{16}_)?(?P<paper>.+?)_p(?P<page>\d+)_jpg\.rf\.")


def parse_name(name):
    m = NAME_RE.match(name)
    if not m:
        return None, None
    return m.group("paper"), int(m.group("page"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="research/datasets/Dataset_800")
    ap.add_argument("--pdf_dir", default="research/datasets/LNCS_Springer")
    ap.add_argument("--out", default="research/layoutnet/outputs/audit/audit_report.json")
    args = ap.parse_args()

    root = Path(args.dataset)
    names = [l.strip().strip('"') for l in (root / "data.yaml").read_text(encoding="utf-8").splitlines()
             if l.strip().startswith("- ")]
    names = [n[2:].strip().strip('"') for n in names]
    pdfs = {p.stem for p in Path(args.pdf_dir).glob("*.pdf")}

    report = {"classes": names, "splits": {}}
    papers_by_split = {}
    for split in ("train", "val", "test"):
        imgs = sorted((root / "images" / split).glob("*.jpg"))
        cls_count = collections.Counter()
        sizes = collections.Counter()
        bad_names, no_label, empty, tiny, oob = [], [], [], 0, 0
        papers = set()
        for img in imgs:
            paper, page = parse_name(img.name)
            if paper is None:
                bad_names.append(img.name)
            else:
                papers.add(paper)
            if len(sizes) < 5 or img.name.endswith("0.jpg"):
                with Image.open(img) as im:
                    sizes[im.size] += 1
            lbl = root / "labels" / split / (img.stem + ".txt")
            if not lbl.exists():
                no_label.append(img.name)
                continue
            lines = [l.split() for l in lbl.read_text().splitlines() if l.strip()]
            if not lines:
                empty.append(img.name)
            for parts in lines:
                c, x, y, w, h = int(parts[0]), *map(float, parts[1:5])
                cls_count[names[c]] += 1
                if w * h < 1e-5:
                    tiny += 1
                if x - w / 2 < -1e-3 or y - h / 2 < -1e-3 or x + w / 2 > 1.001 or y + h / 2 > 1.001:
                    oob += 1
        papers_by_split[split] = papers
        report["splits"][split] = {
            "images": len(imgs),
            "papers": len(papers),
            "papers_missing_pdf": sorted(papers - pdfs)[:20],
            "n_papers_missing_pdf": len(papers - pdfs),
            "image_sizes_sampled": {f"{w}x{h}": n for (w, h), n in sizes.most_common(5)},
            "boxes_per_class": dict(cls_count.most_common()),
            "images_without_label_file": len(no_label),
            "images_with_empty_label": len(empty),
            "tiny_boxes": tiny,
            "out_of_bounds_boxes": oob,
            "unparsed_names": bad_names[:10],
        }

    s = papers_by_split
    report["leakage"] = {
        "train_val": len(s["train"] & s["val"]),
        "train_test": len(s["train"] & s["test"]),
        "val_test": len(s["val"] & s["test"]),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
