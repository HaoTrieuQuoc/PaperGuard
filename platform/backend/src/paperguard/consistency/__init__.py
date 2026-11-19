"""Module ② Consistency: do the numbers of a paper agree with each other?

    report = check_paper(paper_json, pdf_path=..., pages=doc.pages, facttagger_dir=...)

Facts come from FactTagger (LUKE NER + RE, `fact.json`) when its output is available for the paper, otherwise from
the built-in rule-based extractor (`extract.py`). Tables are always read from the PDF by `tables.py`, because the
rule-based table reader gives the row/column/caption context FactTagger's output does not carry.
The comparison itself (Model 3, `checker.py`) is deterministic and the same for both sources.
Output: consistency.json, schema `pg-model3-consistency-1.0` (see docs/platform/consistency.md).
"""
from __future__ import annotations

import time
from collections import Counter
from pathlib import Path

from . import checker, extract, facttagger
from .document import attach_labels, sentences, words_from_pages, words_from_pdf
from .tables import build_tables

__all__ = ["check_paper", "SCHEMA", "export_facttagger_input"]
SCHEMA = checker.SCHEMA
export_facttagger_input = facttagger.export_word_table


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
                facttagger_dir: str | Path | None = None, source: str = "auto", use_linker: bool = True,
                use_ttg: bool = True) -> dict:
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
    m2 = facttagger.load(facttagger_dir) if facttagger_dir and source in ("auto", "facttagger") else None
    if source == "facttagger" and m2 is None:
        warnings.append("Chưa có output FactTagger cho bài này: dùng bộ trích xuất theo luật.")
    text, settings, skipped_x, n_values = extract.text_claims(sents, vocab)
    used = "rules"
    if m2 is not None:
        # hybrid: rule claims are the base; FactTagger adds complete facts at places the rules did not cover.
        # (FactTagger often leaves MODEL/DATASET empty -> "incomplete": those are not comparable on their own.)
        m_text, m_set, m_skip, m_vals = facttagger.to_claims(m2, paper, words, by_block, vocab)
        warnings += m2.get("warnings", [])

        def near(a, b):
            return a["page"] == b["page"] and a.get("bbox") and b.get("bbox") and \
                abs(a["bbox"][0] - b["bbox"][0]) < 6 and abs(a["bbox"][1] - b["bbox"][1]) < 6
        # Where both found the same value, the rule claim stays the base but borrows the slots it lacks from
        # FactTagger (dataset/model/split), e.g. "... on CIFAR-10" said in another clause the rules did not link.
        n_filled = 0
        for r in text:
            m = next((c for c in m_text if near(c, r)), None)
            if m is None:
                continue
            for slot in ("dataset", "model", "split"):
                if not r.get(slot) and m.get(slot) and (slot != "model" or not m["model"].get("ours")):
                    r[slot] = dict(m[slot], how="facttagger")
                    r["caveats"] = list(r.get("caveats") or []) + [f"{slot} lấy từ FactTagger"]
                    r["conf"] = min(r.get("conf", 1.0), 0.7)        # borrowed slot: Tier A only with a confident pair
                    n_filled += 1
        skipped_x["facttagger:slots_filled"] = n_filled
        added = [c for c in m_text if not any(near(c, r) for r in text)]
        text += added
        settings += [c for c in m_set if not any(near(c, r) for r in settings)]
        skipped_x = skipped_x + Counter({k: v for k, v in m_skip.items()})
        skipped_x["facttagger:facts_added"] = len(added)
        n_m2 = sum(1 for f in m2["facts"] if isinstance(f, dict))
        n_ok = sum(1 for f in m2["facts"] if isinstance(f, dict) and str(f.get("status", "")).startswith("complete"))
        if n_m2 and not n_ok:
            warnings.append(f"FactTagger trả {n_m2} fact, không fact nào đủ MODEL/DATASET/METRIC: fact có giá trị + metric "
                            "vẫn được dùng (mô hình tìm trong câu), nhưng chỉ ở mức “cần xem lại”.")
        used = "facttagger+rules"
    # table-anchored claims (anchor.py): the paper's own table rows/columns are the vocabulary. Where they pin a
    # number to a cell, they replace the rule claim at that place.
    from . import anchor
    a_text, a_cells, a_skip = anchor.anchor_claims(tables, sents, anchor.num_agree, vocab)
    at = {(c["block"], tuple(c["evidence_span"])) for c in a_text}
    text = [c for c in text if (c.get("block"), tuple(c.get("evidence_span") or ())) not in at] + a_text
    cells = cells + a_cells
    skipped_x = skipped_x + a_skip
    skipped_x["anchor:claims"] = len(a_text)
    # learned claim <-> cell linker (linker.py), when a model is installed: values the anchored rules did not pin
    from . import linker as L
    lk = L.get_linker() if use_linker else None
    if lk is not None:
        l_text, l_cells, l_skip = L.linker_claims(tables, sents, anchor.num_agree, lk, at)
        lt = {(c["block"], tuple(c["evidence_span"])) for c in l_text}
        text = [c for c in text if (c.get("block"), tuple(c.get("evidence_span") or ())) not in lt] + l_text
        cells = cells + l_cells
        skipped_x = skipped_x + l_skip
        skipped_x["linker:claims"] = len(l_text)
        at |= lt
    # TTG cell ranker + context re-ranking (ttg_linker.py), when installed: the values neither of the above pinned
    from . import ttg_linker as TL
    rk = TL.get_ranker() if use_ttg else None
    if rk is not None:
        g_text, g_cells, g_skip = TL.ttg_claims(tables, sents, anchor.num_agree, rk, at, vocab.proposed)
        gt = {(c["block"], tuple(c["evidence_span"])) for c in g_text}
        text = [c for c in text if (c.get("block"), tuple(c.get("evidence_span") or ())) not in gt] + g_text
        cells = cells + g_cells
        skipped_x = skipped_x + g_skip
        skipped_x["ttg:claims"] = len(g_text)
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
        "inputs": {"facts": used, "facttagger_schema": (m2 or {}).get("schema"), "facttagger_producer": (m2 or {}).get("producer"),
                   "facttagger_dir": str(facttagger_dir) if m2 is not None else None,
                   "word_table": "pages" if pages is not None else "pdf"},
        "warnings": warnings,
        "vocab": {"proposed": vocab.proposed, "ours": sorted(vocab.ours)[:20],
                  "datasets_found": sorted({c["dataset"]["text"] for c in text + cells if c.get("dataset")})[:30],
                  "metrics_paper": sorted({k for k in vocab.metric_forms})[:30]},
        "tables": tables_out,
        **rep,
        "cross_text": {"pairs": x_out[:200],
                       "summary": dict(Counter(o["outcome"] for o in x_out))},
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
    return out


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
