"""Module ② Consistency: do the numbers of a paper agree with each other?

    report = check_paper(paper_json, pdf_path=..., pages=doc.pages, model2_dir=...)

Facts come from Model 2 (LUKE NER + RE, `fact.json`) when its output is available for the paper, otherwise from
the built-in rule-based extractor (`extract.py`). Tables are always read from the PDF by `tables.py`, because the
rule-based table reader gives the row/column/caption context Model 2's output does not carry.
The comparison itself (Model 3, `checker.py`) is deterministic and the same for both sources.
Output: consistency.json, schema `pg-model3-consistency-1.0` (see docs/platform/consistency.md).
"""
from __future__ import annotations

import time
from collections import Counter
from pathlib import Path

from . import checker, extract, model2
from .document import attach_labels, sentences, words_from_pages, words_from_pdf
from .tables import build_tables

__all__ = ["check_paper", "SCHEMA", "export_model2_input"]
SCHEMA = checker.SCHEMA
export_model2_input = model2.export_word_table


def _section_lookup(paper: dict):
    from .document import section_of_blocks

    secs = section_of_blocks(paper)
    blocks = paper["blocks"]

    def of_page(page: int, bbox):
        """Section of a table: the section of the text block just before it."""
        prev = None
        for b in blocks:
            if b["page"] > page or (b["page"] == page and bbox and b["bbox"][1] > bbox[1]):
                break
            prev = b
        return secs.get(prev["id"], ("other", "")) if prev else ("other", "")
    return of_page


def check_paper(paper: dict, pdf_path: str | Path | None = None, pages: list | None = None,
                model2_dir: str | Path | None = None, source: str = "auto") -> dict:
    """Run the whole module on one paper. `paper` is result.json["paper"] (PaperIR JSON)."""
    t0 = time.perf_counter()
    warnings = []
    if pages is not None:
        words = words_from_pages(pages)
    elif pdf_path:
        words = words_from_pdf(str(pdf_path))
    else:
        raise ValueError("Cần pages hoặc pdf_path để đọc vị trí từng từ.")
    by_block = attach_labels(paper, words)
    sents = sentences(paper, by_block)
    vocab = extract.PaperVocab()
    front = " ".join(s.text for s in sents if s.section_kind in ("abstract", "introduction", "front"))
    extract.learn_proposed(vocab, front)
    tables = build_tables(paper, words, str(pdf_path) if pdf_path else None)
    extract.learn_from_tables(tables, vocab)
    extract.learn_acronyms(sents, vocab)
    extract.learn_text_names(sents, vocab, front)
    section_of = _section_lookup(paper)
    cells, skipped_t = extract.table_claims(tables, vocab, section_of)
    m2 = model2.load(model2_dir) if model2_dir and source in ("auto", "model2") else None
    if source == "model2" and m2 is None:
        warnings.append("Chưa có output Model 2 cho bài này: dùng bộ trích xuất theo luật.")
    text, settings, skipped_x, n_values = extract.text_claims(sents, vocab)
    used = "rules"
    if m2 is not None:
        # hybrid: rule claims are the base; Model 2 adds complete facts at places the rules did not cover.
        # (Model 2 often leaves MODEL/DATASET empty -> "incomplete": those are not comparable on their own.)
        m_text, m_set, m_skip, m_vals = model2.to_claims(m2, paper, words, by_block, vocab)
        warnings += m2.get("warnings", [])

        def near(a, b):
            return a["page"] == b["page"] and a.get("bbox") and b.get("bbox") and \
                abs(a["bbox"][0] - b["bbox"][0]) < 6 and abs(a["bbox"][1] - b["bbox"][1]) < 6
        added = [c for c in m_text if not any(near(c, r) for r in text)]
        text += added
        settings += [c for c in m_set if not any(near(c, r) for r in settings)]
        skipped_x = skipped_x + Counter({k: v for k, v in m_skip.items()})
        skipped_x["model2:facts_added"] = len(added)
        n_m2 = sum(1 for f in m2["facts"] if isinstance(f, dict))
        n_ok = sum(1 for f in m2["facts"] if isinstance(f, dict) and str(f.get("status", "")).startswith("complete"))
        if n_m2 and not n_ok:
            warnings.append(f"Model 2 trả {n_m2} fact, không fact nào đủ MODEL/DATASET/METRIC: fact có giá trị + metric "
                            "vẫn được dùng (mô hình tìm trong câu), nhưng chỉ ở mức “cần xem lại”.")
        used = "model2+rules"
    skipped = dict(skipped_t + skipped_x)
    meta = {"n_values": n_values, "skipped": skipped}
    rep = checker.check(text + cells, settings, vocab, meta)
    from . import arith
    a_find, a_sup = arith.check(tables, text + cells, vocab)
    if a_find or a_sup:
        rep["findings"] = a_find + rep["findings"]
        rep["supported"] = rep["supported"] + a_sup
        for k, f in enumerate(rep["findings"]):
            f["finding_id"] = f"C-{k + 1:04d}"
        s = rep["summary"]
        s["n_contradiction"] = sum(f["verdict"] == "contradiction" for f in rep["findings"])
        s["n_needs_review"] = sum(f["verdict"] == "needs_review" for f in rep["findings"])
        s["n_supported"] += len(a_sup)
        s["n_arith_checked"] = len(a_find) + len(a_sup)
    tables_out = [{"table_id": t.table_id, "label": t.label, "page": t.page, "bbox": t.bbox,
                   "caption": t.caption[:200], "rows": t.n_rows, "cols": t.n_cols, "header_rows": t.header_rows,
                   "cells_used": sum(1 for c in cells if c["table"]["table_id"] == t.table_id),
                   "notes": t.notes} for t in tables]
    out = {
        "paper_id": Path(paper.get("file_name") or "paper").stem,
        "schema": SCHEMA,
        "producer": checker.PRODUCER,
        "source": used,
        "inputs": {"facts": used, "model2_schema": (m2 or {}).get("schema"), "model2_producer": (m2 or {}).get("producer"),
                   "model2_dir": str(model2_dir) if m2 is not None else None,
                   "word_table": "pages" if pages is not None else "pdf"},
        "warnings": warnings,
        "vocab": {"proposed": vocab.proposed, "ours": sorted(vocab.ours)[:20],
                  "datasets_found": sorted({c["dataset"]["text"] for c in text + cells if c.get("dataset")})[:30],
                  "metrics_paper": sorted({k for k in vocab.metric_forms})[:30]},
        "tables": tables_out,
        **rep,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
    return out
