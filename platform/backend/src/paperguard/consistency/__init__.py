"""Module ② Consistency: do the numbers of a paper agree with each other?

    report = check_paper(paper_json, pdf_path=..., pages=doc.pages)

Two parts:
  * number consistency (rules): facts from the rule-based extractor (`extract.py`), tables read from the PDF by
    `tables.py`, compared by the deterministic checker (`checker.py`, `arith.py`, `relchange.py`, `crosstext.py`)
  * consistency v2 (`fields/`): Model 1 field tagger + Model 2 field compatibility checker -> report["fields"]
Output: consistency.json, schema `pg-model3-consistency-1.0` (see docs/platform/consistency.md).
"""
from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path

from . import checker, extract
from .document import attach_labels, sentences, words_from_pages, words_from_pdf
from .tables import build_tables

__all__ = ["check_paper", "SCHEMA"]
SCHEMA = checker.SCHEMA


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
                use_fields: bool = True, fields_cache: str | Path | None = None) -> dict:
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
    text, settings, skipped_x, n_values = extract.text_claims(sents, vocab)
    used = "rules"
    # table-anchored claims (anchor.py): the paper's own table rows/columns are the vocabulary. Where they pin a
    # number to a cell, they replace the rule claim at that place.
    from . import anchor
    a_text, a_cells, a_skip = anchor.anchor_claims(tables, sents, anchor.num_agree, vocab)
    at = {(c["block"], tuple(c["evidence_span"])) for c in a_text}
    text = [c for c in text if (c.get("block"), tuple(c.get("evidence_span") or ())) not in at] + a_text
    cells = cells + a_cells
    skipped_x = skipped_x + a_skip
    skipped_x["anchor:claims"] = len(a_text)
    # Phase 3: sentences with several related numbers -> claim frames; observations aligned to one cell each
    from . import claim_frames as CF
    pinned_now = {(c["block"], tuple(c["evidence_span"])) for c in text if c.get("_pinned") is not None
                  and c.get("evidence_span")}
    frames, f_text, f_cells, f_skip = CF.frame_claims(tables, sents, anchor.num_agree, vocab, pinned_now,
                                                      Path(paper.get("file_name") or "paper").stem)
    if f_text:
        ft = {(c["block"], tuple(c["evidence_span"])) for c in f_text}
        text = [c for c in text if (c.get("block"), tuple(c.get("evidence_span") or ())) not in ft] + f_text
        cells = cells + f_cells
    skipped_x = skipped_x + f_skip
    skipped = dict(skipped_t + skipped_x)
    meta = {"n_values": n_values, "skipped": skipped}
    rep = checker.check(text + cells, settings, vocab, meta)
    from . import arith
    a_find, a_sup = arith.check(tables, text + cells, vocab)
    from . import relchange                     # text <-> text: the same improvement of the method, two numbers
    r_find, _ = relchange.check(sents, anchor.own_method_raw(sents), vocab)
    a_find = a_find + r_find
    from . import crosstext                     # Phase 4C: text <-> text between claim frames (same experiment)
    x_find, x_out = crosstext.check(frames)
    a_find = a_find + x_find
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
    try:
        recs = anchor.table_records(tables, vocab)
    except Exception:                           # semantics is a display aid here; never break the report
        recs = {}
    used_cells = {(c["table"]["table_id"], c["table"].get("row"), c["table"].get("col")) for c in cells}
    tables_out = [{"table_id": t.table_id, "label": t.label, "page": t.page, "bbox": t.bbox,
                   "caption": t.caption[:200], "rows": t.n_rows, "cols": t.n_cols, "header_rows": t.header_rows,
                   "cells_used": sum(1 for c in cells if c["table"]["table_id"] == t.table_id),
                   "notes": t.notes, "grid": _grid(t, recs.get(t.table_id), used_cells)} for t in tables]
    out = {
        "paper_id": Path(paper.get("file_name") or "paper").stem,
        "schema": SCHEMA,
        "producer": checker.PRODUCER,
        "source": used,
        "inputs": {"facts": used, "word_table": "pages" if pages is not None else "pdf"},
        "warnings": warnings,
        "vocab": {"proposed": vocab.proposed, "ours": sorted(vocab.ours)[:20],
                  "datasets_found": sorted({c["dataset"]["text"] for c in text + cells if c.get("dataset")})[:30],
                  "metrics_paper": sorted({k for k in vocab.metric_forms})[:30]},
        "tables": tables_out,
        **rep,
        "fields": _fields(sents, fields_cache) if use_fields else None,
        "cross_text": {"pairs": x_out[:200],
                       "summary": dict(Counter(o["outcome"] for o in x_out))},
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
    return out


def _fields(sents, cache) -> dict:
    """Consistency v2 (fields/): Model 1 field tagger + Model 2 compatibility checker. The result depends only on
    the sentences, so it is cached in the job folder (FactTagger reruns do not recompute it)."""
    from . import fields
    c = Path(cache) if cache else None
    if c and c.exists():
        try:
            rep = json.loads(c.read_text(encoding="utf-8"))
            if rep.get("schema") == fields.SCHEMA and rep.get("available"):
                return rep
        except Exception:
            pass
    try:
        rep = fields.check_fields(sents)
    except Exception as e:                        # never break the consistency report
        return {"schema": fields.SCHEMA, "available": False, "reason": f"{type(e).__name__}: {e}", "findings": []}
    if c and rep.get("available"):
        c.parent.mkdir(parents=True, exist_ok=True)
        c.write_text(json.dumps(rep, ensure_ascii=False), encoding="utf-8")
    return rep


def _fv(f):
    return None if f is None or f.value in (None, "") else str(f.value)


def _grid(t, rec, used) -> dict:
    """Row x column view of one table: every value with its row label, column header path and semantic roles."""
    cols = {c.col: c for c in (rec.columns if rec else [])}
    rows = {r.row: r for r in (rec.rows if rec else [])}
    by = {}
    for c in t.cells:
        by.setdefault(c.row, {})[c.col] = c
    ncol = max([c.col for c in t.cells] + [-1]) + 1
    columns = []
    for j in range(ncol):
        ci = cols.get(j)
        hdr = next((by[r][j].col_header for r in sorted(by) if j in by[r] and by[r][j].col_header), [])
        columns.append({"col": j, "header": list(ci.header_path if ci and ci.header_path else hdr),
                        "role": ci.role if ci else None, "metric": _fv(ci.metric) if ci else None,
                        "dataset": _fv(ci.dataset) if ci else None})
    out_rows = []
    for i in sorted(by):
        ri, first = rows.get(i), next(iter(by[i].values()))
        out_rows.append({"row": i, "label": first.row_label, "groups": list(first.groups or []),
                         "role": ri.role if ri else None, "model": _fv(ri.model) if ri else None,
                         "variant": _fv(ri.model_variant) if ri else None,
                         "condition": _fv(ri.condition) if ri else None,
                         "cells": [None if j not in by[i] else
                                   {"text": by[i][j].text, "value": getattr(by[i][j].value, "value", by[i][j].value),
                                    "used": (t.table_id, i, j) in used} for j in range(ncol)]})
    return {"columns": columns, "rows": out_rows}
