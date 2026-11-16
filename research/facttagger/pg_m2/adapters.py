"""Build the word table for NEW papers (inference).

Preferred input: the same word-table CSV the team already produces (columns of *_ner.csv:
paper_id,page,order,text,x0,y0,x1,y1,pdf_x0..pdf_y1,source_block,source_line,layout_label,region).
Labels columns are ignored. This guarantees the same layout/region conventions as training.

Fallback: PDF (+ optional Model-1 predictions.json) -> PyMuPDF words; layout labels from Model-1
boxes when they can be parsed; regions from simple geometry rules. Best effort only.
"""
import json
import os
import re

from .io_data import words_from_rows, add_structure


def _norm_label(l):
    l = str(l or "").lower()
    for k, v in (("table", "table"), ("caption", "caption"), ("title", "section_heading"), ("head", "section_heading"),
                 ("abstract", "abstract_block"), ("reference", "references_block"), ("equation", "equation"),
                 ("formula", "equation"), ("figure", "figure"), ("picture", "figure"), ("author", "author_block"),
                 ("keyword", "keywords_block"), ("list", "body_text"), ("text", "body_text"), ("para", "body_text")):
        if k in l:
            return v
    return "ignore"


def _find_regions(obj, out, page=None):
    """Very tolerant walk over a Model-1 predictions JSON: collect (page, bbox, label, score)."""
    if isinstance(obj, dict):
        pg = obj.get("page", obj.get("page_no", obj.get("page_number", page)))
        box = obj.get("bbox") or obj.get("box") or obj.get("bbox_pdf")
        lab = obj.get("label") or obj.get("category") or obj.get("class") or obj.get("layout_label")
        if box is not None and lab is not None and isinstance(box, (list, tuple)) and len(box) == 4:
            out.append((pg, [float(x) for x in box], _norm_label(lab), float(obj.get("score", obj.get("confidence", 1.0)))))
        for v in obj.values():
            if isinstance(v, (dict, list)):
                _find_regions(v, out, pg)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _find_regions(v, out, page)


def words_from_pdf(pdf_path, model1_json=None):
    try:
        import pymupdf as fitz
    except ImportError:  # older PyMuPDF
        import fitz
    doc = fitz.open(pdf_path)
    regions = []
    if model1_json and os.path.exists(model1_json):
        with open(model1_json, encoding="utf-8") as f:
            _find_regions(json.load(f), regions)
    rows = []
    ref_mode = False
    for pno, page in enumerate(doc, start=1):
        W, H = page.rect.width, page.rect.height
        words = page.get_text("words")  # x0,y0,x1,y1,word,block,line,wordno
        pregs = [r for r in regions if r[0] in (pno, pno - 1, None)]
        # detect coordinate system of Model-1 boxes (0-1000 normalized vs points)
        norm1000 = bool(pregs) and max(max(r[1]) for r in pregs) > max(W, H) * 1.05
        lines = {}
        for w in words:
            lines.setdefault((w[5], w[6]), []).append(w)
        for k, w in enumerate(words):
            x0, y0, x1, y1, txt, b, l, _ = w
            nb = [x0 / W * 1000, y0 / H * 1000, x1 / W * 1000, y1 / H * 1000]
            lab, conf = "ignore", 0.0
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            for (_pg, box, rl, sc) in pregs:
                bx = [box[0] / 1000 * W, box[1] / 1000 * H, box[2] / 1000 * W, box[3] / 1000 * H] if norm1000 else box
                if bx[0] <= cx <= bx[2] and bx[1] <= cy <= bx[3] and sc >= conf:
                    lab, conf = rl, sc
            line_text = " ".join(x[4] for x in lines[(b, l)])
            ln = len(lines[(b, l)])
            if re.match(r"^\s*(references|bibliography)\s*$", line_text, re.I):
                ref_mode = True
            region = "body"
            if ref_mode or lab == "references_block":
                region = "references"
            elif (y1 < 0.09 * H or y0 > 0.91 * H) and ln <= 14:
                region = "header_footer"
            elif lab == "section_heading":
                region = "heading"
            elif lab == "author_block":
                region = "author"
            elif lab == "equation":
                region = "equation_line"
            elif lab == "figure":
                region = "figure_body"
            rows.append({"_page": pno, "_order": k, "text": txt, "x0": round(nb[0]), "y0": round(nb[1]),
                         "x1": round(nb[2]), "y1": round(nb[3]), "pdf_x0": x0, "pdf_y0": y0, "pdf_x1": x1, "pdf_y1": y1,
                         "source_block": b, "source_line": l, "layout_label": lab, "region": region})
    return rows


def paper_from_csv(csv_path, paper_id=None):
    from .io_data import read_words
    W = read_words(csv_path)
    pid = paper_id or os.path.basename(csv_path).rsplit(".", 1)[0].replace("_ner", "").replace("_words", "")
    paper = {"paper_id": pid, "words": W, "entities": [], "rejected": [], "relations": [], "facts": {},
             "has_ner": False, "has_re": False, "has_fact": False, "gold": False}
    return add_structure(paper)


def paper_from_pdf(pdf_path, model1_json=None, paper_id=None):
    rows = words_from_pdf(pdf_path, model1_json)
    pid = paper_id or os.path.splitext(os.path.basename(pdf_path))[0]
    paper = {"paper_id": pid, "words": words_from_rows(rows), "entities": [], "rejected": [], "relations": [],
             "facts": {}, "has_ner": False, "has_re": False, "has_fact": False, "gold": False}
    return add_structure(paper)
