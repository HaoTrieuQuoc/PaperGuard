"""Module 2 Consistency (v2): end-to-end paper check with Model 1 (FieldTagger) + Model 2 (FieldCompat)."""
import os
import tempfile

import fitz

from paperguard.consistency import check_paper


def _paper(abstract: str, body: str, concl: str):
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
    put("5 Conclusion", "section_heading")
    put(concl, "body_text")
    path = os.path.join(tempfile.gettempdir(), "pg_cons_test.pdf")
    doc.save(path)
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
    secs = [{"block": b["id"], "level": 1, "number": b["text"].split()[0], "title": " ".join(b["text"].split()[1:]),
             "canonical": b["text"].split()[1].lower()} for b in ir_blocks if b["label"] == "section_heading"]
    paper = {"file_name": "t.pdf", "pages": [{"page": 1, "width": 595, "height": 842}], "blocks": ir_blocks,
             "sections": secs, "captions": [], "objects": []}
    return paper, path


def test_check_paper_runs_only_the_two_models():
    paper, pdf = _paper("Our method achieves an accuracy of 134.2% on CIFAR-10.",
                        "We propose PG-Net, a network trained with Adam and learning rate 1e-4.",
                        "PG-Net reaches 92.3% accuracy on CIFAR-10.")
    rep = check_paper(paper, pdf_path=pdf)
    assert rep["schema"] == "pg-consistency-2.3"
    assert "summary" not in rep and "supported" not in rep
    if rep["available"]:
        assert set(rep["card"]) >= {"MODEL", "DATASET", "METRIC"}
        assert "pairs" in rep and len(rep["pairs"]) == rep["n_pairs"]
        assert all(p["label"] in ("COMPATIBLE", "UNUSUAL", "INCOMPATIBLE", "UNKNOWN") for p in rep["pairs"])
        assert all(f["label"] in ("UNUSUAL", "INCOMPATIBLE") for f in rep["findings"])
