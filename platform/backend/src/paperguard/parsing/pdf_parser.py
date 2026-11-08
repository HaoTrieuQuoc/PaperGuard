"""PDF parsing layer (kept identical to research/layoutnet/pglayoutnet/pdf_parser.py so features match training): native-text words with font style, plus non-text visual regions.

Coordinates are PDF points in the page's unrotated display space (same frame PyMuPDF uses
when rendering the page), so they map to the rendered page image by a single scale factor.
"""

import re

import fitz
import numpy as np
from scipy import ndimage

fitz.TOOLS.mupdf_display_errors(False)

# PDF font flags miss bold/italic for many Type1 fonts (Computer Modern), so also look at the name.
BOLD_FONT_RE = re.compile(r"bold|black|heavy|semibold|demi|medium|cmbx|cmb\d|cmssbx|\bb\b", re.I)
ITALIC_FONT_RE = re.compile(r"italic|oblique|cmti|cmmi|cmsl|cmmib", re.I)

# get_bboxlog() entry types that paint non-text content.
VISUAL_OPS = ("fill-path", "stroke-path", "fill-image", "fill-imgmask", "fill-shade")


def _clean_text(s):
    """Re-pair UTF-16 surrogates some PDFs emit for math alphanumerics; replace lone ones."""
    return s.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def _font_style(span):
    font = span["font"]
    bold = bool(span["flags"] & 16) or bool(BOLD_FONT_RE.search(font))
    italic = bool(span["flags"] & 2) or bool(ITALIC_FONT_RE.search(font))
    return bold, italic


def extract_words(page):
    """Split rawdict spans into whitespace-delimited words carrying their span's font style.

    Returns a list of dicts: text, bbox [x0, y0, x1, y1], block, line, size, bold, italic, font.
    """
    clip = page.rect
    words = []
    raw = page.get_text("rawdict")
    for b_idx, block in enumerate(raw["blocks"]):
        if block["type"] != 0:
            continue
        for l_idx, line in enumerate(block["lines"]):
            for span in line["spans"]:
                bold, italic = _font_style(span)
                chars = []
                for ch in span["chars"] + [None]:
                    if ch is not None and not ch["c"].isspace():
                        chars.append(ch)
                        continue
                    if chars:
                        x0 = max(min(c["bbox"][0] for c in chars), clip.x0)
                        y0 = max(min(c["bbox"][1] for c in chars), clip.y0)
                        x1 = min(max(c["bbox"][2] for c in chars), clip.x1)
                        y1 = min(max(c["bbox"][3] for c in chars), clip.y1)
                        if x1 > x0 and y1 > y0:
                            words.append({
                                "text": _clean_text("".join(c["c"] for c in chars)),
                                "bbox": [x0, y0, x1, y1],
                                "block": b_idx,
                                "line": l_idx,
                                "size": span["size"],
                                "bold": bold,
                                "italic": italic,
                                "font": span["font"],
                            })
                        chars = []
    return words


def extract_visual_regions(page, cell=2.0, dilate=3, min_area=150.0, max_page_frac=0.9, with_stats=False):
    """Group painted paths/images into connected regions (figure, table rules, image equations).

    Paint operations are rasterised onto a coarse occupancy grid (``cell`` points per pixel),
    dilated so that nearby strokes merge, and split into connected components.

    With ``with_stats`` each region also reports its composition, which separates tables from
    figures (tables are drawn almost only with thin rules, figures with images / thick paths):
    ``n_img`` raster images, ``n_path`` vector paths, ``n_thin`` paths thinner than 1.5 pt,
    ``n_fillbox`` filled boxes at least 4 pt on both sides.
    """
    rect = page.rect
    page_area = rect.width * rect.height
    gw, gh = int(rect.width / cell) + 1, int(rect.height / cell) + 1
    grid = np.zeros((gh, gw), dtype=bool)
    ops = []
    for op, bbox in page.get_bboxlog():
        if op not in VISUAL_OPS:
            continue
        r = fitz.Rect(bbox) & rect
        if r.width * r.height > max_page_frac * page_area:
            continue  # page background / white fill
        if r.width <= 0 and r.height <= 0:
            continue
        x0, y0 = int(r.x0 / cell), int(r.y0 / cell)
        x1, y1 = int(r.x1 / cell), int(r.y1 / cell)
        grid[y0:y1 + 1, x0:x1 + 1] = True
        ops.append((op, r))
    if not grid.any():
        return []
    labeled, n = ndimage.label(ndimage.binary_dilation(grid, iterations=dilate))
    comp = np.zeros((n + 1, 4), dtype=np.int64)  # n_img, n_path, n_thin, n_fillbox per component
    if with_stats:
        for op, r in ops:
            cy, cx = int((r.y0 + r.y1) / 2 / cell), int((r.x0 + r.x1) / 2 / cell)
            if not (0 <= cy < gh and 0 <= cx < gw) or labeled[cy, cx] == 0:
                continue
            k = labeled[cy, cx]
            if op in ("fill-image", "fill-imgmask", "fill-shade"):
                comp[k, 0] += 1
            else:
                comp[k, 1] += 1
                if min(r.width, r.height) < 1.5:
                    comp[k, 2] += 1
                elif op == "fill-path" and min(r.width, r.height) >= 4:
                    comp[k, 3] += 1
    regions = []
    for k, sl in enumerate(ndimage.find_objects(labeled), 1):
        ys, xs = sl
        # Undo the dilation margin.
        x0 = max((xs.start + dilate) * cell, rect.x0)
        y0 = max((ys.start + dilate) * cell, rect.y0)
        x1 = min((xs.stop - dilate) * cell, rect.x1)
        y1 = min((ys.stop - dilate) * cell, rect.y1)
        if x1 <= x0 or y1 <= y0:
            x0, y0 = xs.start * cell, ys.start * cell
            x1, y1 = min(xs.stop * cell, rect.x1), min(ys.stop * cell, rect.y1)
        if (x1 - x0) * (y1 - y0) >= min_area:
            if with_stats:
                n_img, n_path, n_thin, n_fill = (int(v) for v in comp[k])
                regions.append({"bbox": [x0, y0, x1, y1], "n_img": n_img, "n_path": n_path,
                                "n_thin": n_thin, "n_fillbox": n_fill})
            else:
                regions.append([x0, y0, x1, y1])
    return regions


def parse_page(page):
    return {
        "width": page.rect.width,
        "height": page.rect.height,
        "words": extract_words(page),
        "regions": extract_visual_regions(page, with_stats=True),
    }
