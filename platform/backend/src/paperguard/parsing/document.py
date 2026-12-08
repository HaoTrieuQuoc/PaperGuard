"""Whole-PDF parsing: every page becomes a record in the same format LayoutNet was trained on.

Pages are parsed in a process pool for long PDFs (PyMuPDF holds the GIL), and each page is also
rendered straight to the 224 x 224 model image so no full-resolution render is ever made.
"""
from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field

import fitz
import numpy as np
from PIL import Image

from .pdf_parser import parse_page

MODEL_IMAGE = 224


def _r(v):
    return round(float(v), 2)


def _image_cover(page) -> float:
    """Share of the page covered by its largest image (about 1.0 for a scanned or pasted-in page)."""
    area = page.rect.width * page.rect.height or 1.0
    best = 0.0
    for info in page.get_image_info():
        r = fitz.Rect(info["bbox"]) & page.rect
        best = max(best, r.width * r.height / area)
    return round(best, 3)


def page_record(page) -> dict:
    """One page -> training-format record (+ the 224 x 224 RGB image the model sees)."""
    parsed = parse_page(page)
    words = parsed["words"]
    fonts = sorted({w["font"] for w in words})
    font_idx = {f: i for i, f in enumerate(fonts)}
    pw, ph = parsed["width"], parsed["height"]
    # non-uniform scale renders the page directly at the model's input size (the processor would
    # otherwise resize a large render down to 224 x 224 anyway)
    pix = page.get_pixmap(matrix=fitz.Matrix(MODEL_IMAGE / pw, MODEL_IMAGE / ph), alpha=False,
                          colorspace=fitz.csRGB)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
    if img.shape[:2] != (MODEL_IMAGE, MODEL_IMAGE):  # rounding can give 223/225 px
        img = np.asarray(Image.fromarray(img).resize((MODEL_IMAGE, MODEL_IMAGE), Image.BILINEAR))
    return {
        "page": page.number + 1,
        "page_size": [_r(pw), _r(ph)],
        "rotation": page.rotation,
        "words": [w["text"] for w in words],
        "bboxes": [[_r(v) for v in w["bbox"]] for w in words],
        "block_ids": [w["block"] for w in words],
        "line_ids": [w["line"] for w in words],
        "font_size": [_r(w["size"]) for w in words],
        "bold": [int(w["bold"]) for w in words],
        "italic": [int(w["italic"]) for w in words],
        "font_id": [font_idx[w["font"]] for w in words],
        "fonts": fonts,
        "regions": [{"bbox": [_r(v) for v in rg["bbox"]], "n_img": rg["n_img"], "n_path": rg["n_path"],
                     "n_thin": rg["n_thin"], "n_fillbox": rg["n_fillbox"]} for rg in parsed["regions"]],
        # the visual regions skip page-sized fills, so a scanned page (one image covering it) is measured here
        "image_cover": _image_cover(page),
        "image": img,
    }


def _parse_range(args):
    path, start, stop = args
    fitz.TOOLS.mupdf_display_errors(False)
    with fitz.open(path) as doc:
        return [page_record(doc[i]) for i in range(start, stop)]


@dataclass
class ParsedDocument:
    path: str
    n_pages: int
    metadata: dict
    fonts: list = field(default_factory=list)  # [{name, type, embedded, pages}]
    pages: list = field(default_factory=list)
    security: dict = field(default_factory=dict)  # encrypted / password / what the reader may do
    links: list = field(default_factory=list)     # [{page, uri, bbox}] of the first two pages (ORCID icons…)


def document_security(doc) -> dict:
    """Springer needs an unlocked PDF: no open password and no restriction on printing or copying text."""
    perm = doc.permissions if doc.is_encrypted else -1
    return {"encrypted": bool(doc.is_encrypted), "needs_pass": bool(doc.needs_pass),
            "can_print": bool(perm & fitz.PDF_PERM_PRINT), "can_copy": bool(perm & fitz.PDF_PERM_COPY),
            "can_modify": bool(perm & fitz.PDF_PERM_MODIFY)}


def document_links(doc, pages=2) -> list[dict]:
    out = []
    for pno in range(min(pages, doc.page_count)):
        for ln in doc[pno].get_links():
            if ln.get("uri"):
                out.append({"page": pno + 1, "uri": ln["uri"], "bbox": [_r(v) for v in ln["from"]]})
    return out


def document_fonts(doc) -> list[dict]:
    """Every font used in the PDF, with its type and whether it is embedded (Springer requires embedding)."""
    seen = {}
    for pno in range(doc.page_count):
        for xref, ext, ftype, basefont, *_ in doc.get_page_fonts(pno, full=False):
            name = basefont.split("+", 1)[-1] if "+" in basefont else basefont
            key = (name, ftype)
            if key not in seen:
                # Type 3 glyphs are drawing procedures inside the PDF itself, so they are always "embedded"
                embedded = ext not in ("n/a", "") or ftype.lower().startswith("type3")
                seen[key] = {"name": name, "type": ftype, "embedded": embedded, "pages": []}
            if pno + 1 not in seen[key]["pages"]:
                seen[key]["pages"].append(pno + 1)
    return list(seen.values())


def parse_document(path: str, pool: ProcessPoolExecutor | None = None, min_pages_parallel: int = 6) -> ParsedDocument:
    with fitz.open(path) as doc:
        n = doc.page_count
        security = document_security(doc)
        if security.get("needs_pass"):
            return ParsedDocument(path, n, {}, [], [], security, [])
        meta = {k: v for k, v in (doc.metadata or {}).items() if v}
        fonts = document_fonts(doc)
        links = document_links(doc)
        if pool is None or n < min_pages_parallel:
            pages = [page_record(doc[i]) for i in range(n)]
            return ParsedDocument(path, n, meta, fonts, pages, security, links)
    workers = getattr(pool, "_max_workers", os.cpu_count() or 2)
    step = max(1, -(-n // workers))
    ranges = [(path, s, min(s + step, n)) for s in range(0, n, step)]
    pages = [p for part in pool.map(_parse_range, ranges) for p in part]
    return ParsedDocument(path, n, meta, fonts, pages, security, links)
