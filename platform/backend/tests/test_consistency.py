"""Module 2 Consistency: number reading, comparison rules, and an end-to-end paper with an injected mismatch."""
import fitz
import pytest
import os
import tempfile

from paperguard.consistency import check_paper
from paperguard.consistency.numbers import near_miss, overlap, parse_number

PCT = 1.0


def test_rounding_intervals():
    a, b = parse_number("92"), parse_number("92.9")
    assert not overlap(a.interval(), b.interval())           # 92.9 rounds to 93
    assert overlap(parse_number("0.887").interval(100), parse_number("88.7%").interval())
    assert not overlap(parse_number("3e-4").interval(), parse_number("5e-4").interval())
    assert parse_number("1,024").value == 1024 and parse_number("50K").value == 50000
    assert parse_number("85.1±0.3").std == 0.3


def test_near_miss():
    assert near_miss(parse_number("0.1473"), parse_number("0.1472"), 1, 1)
    assert near_miss(parse_number("92.31"), parse_number("92.13"), 1, 1)       # adjacent swap
    assert not near_miss(parse_number("0.1386"), parse_number("0.8163"), 1, 1)


def _paper(abstract: str, body: str, concl: str, rows):
    """A one-column paper: PDF + the PaperIR JSON LayoutNet would give for it."""
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    blocks, y = [], 80
    def put(text, label, x=80, size=10):
        nonlocal y
        r = fitz.Rect(x, y, 515, y + 60)
        page.insert_textbox(r, text, fontsize=size)
        blocks.append((label, r))
        y += 70
    put("Abstract. " + abstract, "abstract_block")
    put("1 Introduction", "section_heading")
    put(body, "body_text")
    put("Table 1. Results on CIFAR-10.", "caption")
    ty = y
    for k, row in enumerate([("Method", "Accuracy", "F1")] + rows):
        for j, cell in enumerate(row):
            page.insert_text((90 + j * 140, ty + 12 * k), cell, fontsize=9)
    page.draw_line((85, ty - 10), (480, ty - 10))
    page.draw_line((85, ty + 3), (480, ty + 3))
    tb = fitz.Rect(85, ty - 10, 480, ty + 12 * len(rows) + 4)
    y = ty + 12 * len(rows) + 30
    put("5 Conclusion", "section_heading")
    put(concl, "body_text")
    path = os.path.join(tempfile.gettempdir(), "pg_cons_test.pdf")   # Windows has no /tmp
    doc.save(path)
    words = {}
    with fitz.open(path) as d:
        from paperguard.parsing.pdf_parser import extract_words
        ws = extract_words(d[0])
    ir_blocks = []
    for k, (label, r) in enumerate(blocks):
        mine = [w for w in ws if r.contains(fitz.Point((w["bbox"][0] + w["bbox"][2]) / 2, (w["bbox"][1] + w["bbox"][3]) / 2))]
        if mine:
            ir_blocks.append({"id": f"p1-b{k}", "page": 1, "label": label, "text": " ".join(w["text"] for w in mine),
                              "bbox": [min(w["bbox"][0] for w in mine), min(w["bbox"][1] for w in mine),
                                       max(w["bbox"][2] for w in mine), max(w["bbox"][3] for w in mine)]})
    tws = [w for w in ws if tb.contains(fitz.Point((w["bbox"][0] + w["bbox"][2]) / 2, (w["bbox"][1] + w["bbox"][3]) / 2))]
    ir_blocks.append({"id": "p1-bt", "page": 1, "label": "table", "text": "", "bbox": list(tb)})
    cap = next(b for b in ir_blocks if b["label"] == "caption")
    secs = [{"block": b["id"], "level": 1, "number": b["text"].split()[0], "title": " ".join(b["text"].split()[1:]),
             "canonical": b["text"].split()[1].lower()} for b in ir_blocks if b["label"] == "section_heading"]
    paper = {"file_name": "t.pdf", "pages": [{"page": 1, "width": 595, "height": 842}], "blocks": ir_blocks,
             "sections": secs, "captions": [{"id": cap["id"], "kind": "table", "number": 1, "page": 1, "bbox": cap["bbox"],
                                            "text": cap["text"]}],
             "objects": [{"id": "p1-o0", "page": 1, "bbox": list(tb), "kind": "table", "caption": cap["id"]}]}
    assert tws
    return paper, path


ROWS = [("ResNet-18", "88.10", "86.40"), ("PG-Net (ours)", "92.30", "90.70")]


def test_consistent_paper_has_no_findings():
    paper, pdf = _paper("Our method achieves an accuracy of 92.3% on CIFAR-10.",
                        "We propose PG-Net, a network for images.", "PG-Net reaches 92.3% accuracy on CIFAR-10.", ROWS)
    rep = check_paper(paper, pdf_path=pdf)
    assert rep["summary"]["n_supported"] >= 2
    assert rep["findings"] == []


def test_injected_mismatch_is_a_contradiction():
    paper, pdf = _paper("Our method achieves an accuracy of 94.1% on CIFAR-10.",
                        "We propose PG-Net, a network for images.", "PG-Net reaches 92.3% accuracy on CIFAR-10.", ROWS)
    rep = check_paper(paper, pdf_path=pdf)
    f = [x for x in rep["findings"] if x["verdict"] == "contradiction"]
    assert f and f[0]["severity"] == "high"
    outl = [c for c in f[0]["claims"] if c["is_outlier"]]
    assert outl and outl[0]["section_kind"] == "abstract" and outl[0]["page"] == 1 and outl[0]["highlights"]


def test_fraction_vs_percent_agree():
    paper, pdf = _paper("Our method achieves an accuracy of 0.923 on CIFAR-10.",
                        "We propose PG-Net, a network for images.", "Nothing else.", ROWS)
    assert check_paper(paper, pdf_path=pdf)["findings"] == []
