"""Draw the P2 block predictions of outputs/demo_p2/predictions.json on the full-size page images.

    python scripts/export_p2_page_images.py 1 2     # pages 1 and 2 of the demo -> docs/images/output_v2_trang{n}.png
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
IMG_ROOT = ROOT.parent / "datasets" / "Dataset_800"
OUT = ROOT / "docs/images"
COLORS = {"abstract_block": "#7c3aed", "author_block": "#db2777", "body_text": "#64748b", "caption": "#059669",
          "equation": "#d97706", "figure": "#2563eb", "ignore": "#a3a3a3", "keywords_block": "#0891b2",
          "references_block": "#9333ea", "section_heading": "#dc2626", "table": "#ea580c", "title": "#be123c"}
WRONG = "#c0392b"


def font(size, bold=True):
    for name in (("segoeuib.ttf" if bold else "segoeui.ttf"), "arialbd.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def rgb(h, a=255):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) + (a,)


def put_tag(dl, box, tag, color, f, lw):
    tw, th = dl.textbbox((0, 0), tag, font=f)[2:]
    ty = max(box[1] - th - 2 * lw, 0)
    dl.rectangle([box[0], ty, box[0] + tw + 4 * lw, ty + th + 2 * lw], fill=rgb(color))
    dl.text((box[0] + 2 * lw, ty), tag, font=f, fill=(255, 255, 255, 255))


def draw_page(p):
    img = Image.open(IMG_ROOT / p["image"]).convert("RGBA")
    sx, sy = img.width / p["page_size_pt"][0], img.height / p["page_size_pt"][1]
    lw = max(2, round(img.width / 600))
    f = font(max(14, round(img.width / 75)))
    fill = Image.new("RGBA", img.size, (0, 0, 0, 0))
    lines = Image.new("RGBA", img.size, (0, 0, 0, 0))
    df, dl = ImageDraw.Draw(fill), ImageDraw.Draw(lines)
    pad = 3 * lw
    # text inside figures/tables comes as many tiny blocks: box each one, but tag the group once
    GROUPED = ("figure", "table")
    groups = {}
    for b in p["blocks"]:
        x0, y0, x1, y1 = b["bbox_pt"]
        box = [x0 * sx - pad, y0 * sy - pad, x1 * sx + pad, y1 * sy + pad]
        wrong = b["gt_label"] and b["label"] != b["gt_label"]
        c = COLORS[b["label"]]
        df.rectangle(box, fill=rgb(c, 34))
        dl.rectangle(box, outline=rgb(WRONG if wrong else c), width=lw * (2 if wrong else 1))
        if b["label"] in GROUPED and not wrong:
            groups.setdefault(b["label"], []).append((box, b["confidence"]))
            continue
        tag = f"{b['label']} {b['confidence']:.2f}" + (f"  (đúng: {b['gt_label']})" if wrong else "")
        put_tag(dl, box, tag, WRONG if wrong else c, f, lw)
    for lab, items in groups.items():
        u = [min(x[0][0] for x in items), min(x[0][1] for x in items),
             max(x[0][2] for x in items), max(x[0][3] for x in items)]
        dl.rectangle(u, outline=rgb(COLORS[lab]), width=lw)
        conf = sum(x[1] for x in items) / len(items)
        put_tag(dl, u, f"{lab} ×{len(items)} block · {conf:.2f}", COLORS[lab], f, lw)
    page = Image.alpha_composite(Image.alpha_composite(img, fill), lines)
    bb = [b["bbox_pt"] for b in p["blocks"]]
    m = round(img.width / 25)
    page = page.crop((max(min(x[0] for x in bb) * sx - m, 0), max(min(x[1] for x in bb) * sy - 2 * m, 0),
                      min(max(x[2] for x in bb) * sx + m, img.width), min(max(x[3] for x in bb) * sy + m, img.height)))
    img = page

    # legend strip with the labels present on this page
    used = sorted({b["label"] for b in p["blocks"]})
    fs = font(max(16, round(img.width / 60)), bold=False)
    ft = font(max(18, round(img.width / 55)))
    H = round(img.width / 14)
    strip = Image.new("RGBA", (img.width, H), (255, 255, 255, 255))
    ds = ImageDraw.Draw(strip)
    title = f"LayoutNet v2 · {p['paper']} · trang {p['page']}/{p['n_pages_in_paper']} · {len(p['blocks'])} block"
    ds.text((H // 4, H // 10), title, font=ft, fill=(29, 33, 41, 255))
    x, y, sw = H // 4, H // 2 + H // 20, H // 4
    for lab in used:
        ds.rectangle([x, y + 4, x + sw, y + 4 + sw], fill=rgb(COLORS[lab]))
        ds.text((x + sw + 8, y), lab, font=fs, fill=(29, 33, 41, 255))
        x += sw + 24 + ds.textbbox((0, 0), lab, font=fs)[2]
    out = Image.new("RGB", (img.width, img.height + H), "white")
    out.paste(strip.convert("RGB"), (0, 0))
    out.paste(page.convert("RGB"), (0, H))
    return out


def main():
    data = json.load(open(ROOT / "outputs/demo_p2/predictions.json", encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    for n in map(int, sys.argv[1:] or ["1", "2"]):
        path = OUT / f"output_v2_trang{n}.png"
        draw_page(data["pages"][n - 1]).save(path, optimize=True)
        print(path)


if __name__ == "__main__":
    main()
