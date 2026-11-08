"""End to end on real PDFs, including controlled errors written into the PDF itself."""
import fitz
import pytest

from conftest import SAMPLE_PDF, SAMPLE_PDF_2, need
from paperguard.pipeline import run_pipeline


def _rules(res):
    return {r["rule_id"]: r for r in res["format"]["rules"]}


def test_pipeline_on_real_lncs_paper(engine, template):
    res = run_pipeline(need(SAMPLE_PDF), engine, template)
    paper, rules = res["paper"], _rules(res)
    assert paper["n_pages"] == 22
    assert paper["front"]["title"]["text"].startswith("Interpretable")
    assert [s["number"] for s in paper["sections"] if s["level"] == 1 and s["numbered"]] == ["1", "2", "3", "4", "5", "6"]
    assert len(paper["references"]["entries"]) == 53
    assert sum(c["kind"] == "figure" for c in paper["captions"]) == 11
    for rid in ("F-PAGE-01", "F-PAGE-04", "F-FRONT-01", "F-FRONT-02", "F-SEC-03", "F-SEC-04", "F-CAP-03",
                "F-TYPO-01", "F-TYPO-04", "F-REF-02"):
        assert rules[rid]["status"] == "pass", (rid, rules[rid])
    assert res["timings"]["total_ms"] > 0


def _replace_text(src, dst, page_no, old, new):
    """Controlled error: overwrite one piece of text in the PDF (same position, similar size)."""
    doc = fitz.open(src)
    page = doc[page_no - 1]
    hits = page.search_for(old)
    assert hits, f"{old!r} not on page {page_no}"
    r = hits[0]
    size = None
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                if old.split()[0] in s["text"] and fitz.Rect(s["bbox"]).intersects(r):
                    size = s["size"]
    page.add_redact_annot(r)
    page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE, graphics=fitz.PDF_REDACT_LINE_ART_NONE)
    page.insert_text((r.x0, r.y1 - 2), new, fontsize=size or 10, fontname="tibo")
    doc.save(dst)


def test_controlled_error_heading_number(engine, template, tmp_path):
    """Renumber "2 Background…" to "3 Background…": numbering rule must flag the jump."""
    dst = tmp_path / "renumbered.pdf"
    _replace_text(str(need(SAMPLE_PDF)), str(dst), 2, "2 Background", "3 Background")
    rules = _rules(run_pipeline(dst, engine, template))
    assert rules["F-SEC-03"]["status"] == "fail"


def test_controlled_error_caption_label(engine, template, tmp_path):
    """Write "Figure 1." instead of "Fig. 1.": caption label rule must flag it."""
    src = need(SAMPLE_PDF)
    page_no = next(i + 1 for i, p in enumerate(fitz.open(src)) if p.search_for("Fig. 1."))
    dst = tmp_path / "figure_label.pdf"
    _replace_text(str(src), str(dst), page_no, "Fig. 1.", "Figure 1.")
    rules = _rules(run_pipeline(dst, engine, template))
    assert rules["F-CAP-01"]["status"] == "fail"


def test_two_column_paper_is_rejected(engine, template):
    """A two-column (IEEE-style) paper is the wrong template: the whole paper is rejected, nothing else is checked."""
    pdf = need(SAMPLE_PDF.parent / "978-3-031-26422-1_28.pdf")
    res = run_pipeline(pdf, engine, template)
    fmt = res["format"]
    assert fmt["rejected"]["rule_id"] == "F-PAGE-03"
    assert _rules(res)["F-PAGE-03"]["status"] == "fail"
    assert {f["rule_id"] for f in fmt["findings"]} == {"F-PAGE-03"}
    assert _rules(res)["F-SEC-03"]["status"] == "not_applicable"
    assert res["references"] is None                               # reading order is wrong too: not checked


def test_table_paper_runs(engine, template):
    res = run_pipeline(need(SAMPLE_PDF_2), engine, template)
    assert any(c["kind"] == "table" for c in res["paper"]["captions"])
