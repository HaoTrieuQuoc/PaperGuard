"""Draw aligned word labels over page images to verify the Roboflow -> PDF projection.

Thin outline = Roboflow GT box; filled box = PDF word coloured by its assigned label
(grey = no label); dashed-looking black outline = parsed visual region.

Usage:
    python research/layoutnet/scripts/visualize_alignment.py --data research/layoutnet/outputs/data_v1/val.jsonl.gz \
        --dataset research/datasets/Dataset_800 --n 20
"""

import argparse
import gzip
import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pglayoutnet import CLASS_NAMES  # noqa: E402

COLORS = [
    (230, 25, 75), (60, 180, 75), (0, 130, 200), (245, 130, 48), (145, 30, 180), (70, 240, 240),
    (160, 160, 160), (240, 50, 230), (128, 128, 0), (0, 0, 128), (170, 110, 40), (255, 0, 0),
]


def draw_page(rec, dataset, width=1100):
    img = Image.open(Path(dataset) / rec["image"]).convert("RGB")
    s = img.width / rec["page_size"][0]
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for box, lab in zip(rec["bboxes"], rec["word_labels"]):
        col = COLORS[lab] if lab >= 0 else (90, 90, 90)
        od.rectangle([v * s for v in box], fill=col + (90,))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    d = ImageDraw.Draw(img)
    for g in rec["gt"]:
        d.rectangle([v * s for v in g["bbox"]], outline=COLORS[g["label"]], width=5)
        d.text((g["bbox"][0] * s + 6, g["bbox"][1] * s + 4), CLASS_NAMES[g["label"]], fill=COLORS[g["label"]])
    for r in rec["regions"]:
        d.rectangle([v * s for v in r["bbox"]], outline=(0, 0, 0), width=2)
    return img.resize((width, int(img.height * width / img.width)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="research/layoutnet/outputs/data_v1/val.jsonl.gz")
    ap.add_argument("--dataset", default="research/datasets/Dataset_800")
    ap.add_argument("--out_dir", default="research/layoutnet/outputs/data_v1/alignment_check")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    with gzip.open(args.data, "rt", encoding="utf-8") as f:
        recs = [json.loads(l) for l in f]
    random.Random(args.seed).shuffle(recs)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for rec in recs[: args.n]:
        draw_page(rec, args.dataset).save(out / f"{rec['paper']}_p{rec['page']:02d}.png")
    # Legend
    leg = Image.new("RGB", (300, 20 * len(CLASS_NAMES) + 10), "white")
    d = ImageDraw.Draw(leg)
    for i, name in enumerate(CLASS_NAMES):
        d.rectangle([8, 8 + 20 * i, 24, 22 + 20 * i], fill=COLORS[i])
        d.text((32, 8 + 20 * i), name, fill="black")
    leg.save(out / "_legend.png")
    print(f"wrote {min(args.n, len(recs))} pages to {out}")


if __name__ == "__main__":
    main()
