"""Module ② Consistency (v2): Model 1 field tagger + Model 2 field compatibility checker.

    report = check_paper(paper_json, pdf_path=..., pages=doc.pages)

The paper's sentences (LayoutNet blocks -> `document.sentences`) go through `fields.check_fields`: Model 1 tags
DATASET / MODEL / METRIC / STAGE / OPTIMIZER / HPARAM_NAME / HPARAM_VALUE / VALUE, field pairs in one sentence are
linked, Model 2 labels each pair COMPATIBLE / UNUSUAL / INCOMPATIBLE / UNKNOWN. Output: consistency.json with the
field card and the findings (UNUSUAL / INCOMPATIBLE) with page and PDF boxes, schema `pg-consistency-2.1`.

The other modules of this package (tables, claim frames, anchors, ...) are a library for research/consistency_v2
(silver labels); the app does not run the old number check any more.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from .document import attach_labels, sentences, words_from_pages, words_from_pdf

__all__ = ["check_paper", "SCHEMA"]
SCHEMA = "pg-consistency-2.1"


def check_paper(paper: dict, pdf_path: str | Path | None = None, pages: list | None = None,
                fields_cache: str | Path | None = None, **_ignored) -> dict:
    """Run consistency v2 on one paper. `paper` is result.json["paper"] (PaperIR JSON)."""
    t0 = time.perf_counter()
    if pages is not None:
        words = words_from_pages(pages)
    elif pdf_path:
        words = words_from_pdf(str(pdf_path))
    else:
        raise ValueError("Cần pages hoặc pdf_path để đọc vị trí từng từ.")
    sents = sentences(paper, attach_labels(paper, words))
    rep = _fields(sents, fields_cache)
    return {"paper_id": Path(paper.get("file_name") or "paper").stem, **rep, "schema": SCHEMA,
            "fields_schema": rep.get("schema"), "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1)}


def _fields(sents, cache) -> dict:
    """Consistency v2 (fields/): Model 1 field tagger + Model 2 compatibility checker. The result depends only on
    the sentences, so it is cached in the job folder."""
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
