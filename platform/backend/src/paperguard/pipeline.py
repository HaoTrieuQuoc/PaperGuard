"""PDF -> parse -> LayoutNet -> PaperIR -> Check Format, with per-stage timings.

Later modules (Consistency, References, Memory) plug in after the PaperIR stage and read the same IR.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

from .format_engine.core import run_rules
from .ir.builder import build_paper_ir, paper_ir_to_json
from .parsing.document import parse_document
from .preflight import build_preflight_rejection, check_preflight
from .references import offline_check

STAGES = ["parse", "layout", "structure", "format", "consistency"]


def run_pipeline(pdf_path: str | Path, engine, template: dict, pool=None, on_stage=None, consistency_cfg: dict | None = None,
                 work_dir: str | Path | None = None) -> dict:
    timings = {}

    def stage(name):
        if on_stage:
            on_stage(name)
        return time.perf_counter()

    t_all = time.perf_counter()
    t = stage("parse")
    doc = parse_document(str(pdf_path), pool)
    timings["parse_ms"] = round((time.perf_counter() - t) * 1000, 1)

    rej = check_preflight(doc)
    if rej is not None:
        paper_json, report = build_preflight_rejection(doc, Path(pdf_path).name, template, rej)
        timings.update(
            layout_ms=0.0,
            structure_ms=0.0,
            format_ms=0.0,
            consistency_ms=0.0,
            references_ms=0.0,
            total_ms=round((time.perf_counter() - t_all) * 1000, 1),
            pages=doc.n_pages,
        )
        timings["ms_per_page"] = round(timings["total_ms"] / max(doc.n_pages, 1), 1)
        return {"paper": paper_json, "format": report, "references": None, "consistency": None, "timings": timings}

    t = stage("layout")
    layout = engine.predict(doc.pages, n_pages=doc.n_pages)
    timings["layout_ms"] = round((time.perf_counter() - t) * 1000, 1)
    timings["layout_detail"] = layout.get("timings", {})

    t = stage("structure")
    ir = build_paper_ir(doc, layout, Path(pdf_path).name)
    timings["structure_ms"] = round((time.perf_counter() - t) * 1000, 1)

    t = stage("format")
    report = run_rules(ir, template)
    timings["format_ms"] = round((time.perf_counter() - t) * 1000, 1)

    t = stage("consistency")
    cons = None
    ccfg = consistency_cfg or {}
    if ccfg.get("enabled", True) and not report.get("rejected"):
        cons = run_consistency(paper_ir_to_json(ir), pdf_path, doc.pages, work_dir, ccfg)
    timings["consistency_ms"] = round((time.perf_counter() - t) * 1000, 1)

    t = time.perf_counter()                       # offline part of Check References (no network)
    refs = None if report.get("rejected") else offline_check(ir)
    timings["references_ms"] = round((time.perf_counter() - t) * 1000, 1)
    timings["total_ms"] = round((time.perf_counter() - t_all) * 1000, 1)
    timings["pages"] = doc.n_pages
    timings["ms_per_page"] = round(timings["total_ms"] / max(doc.n_pages, 1), 1)
    return {"paper": paper_ir_to_json(ir), "format": report, "references": refs, "consistency": cons,
            "timings": timings}


def run_consistency(paper: dict, pdf_path, pages=None, work_dir=None, cfg: dict | None = None) -> dict:
    """Module ② on one paper: Model 2 field tagger + Model 3 compatibility checker (cached in <job>/fields.json).
    Never raises."""
    import traceback

    from .consistency import SCHEMA, check_paper

    try:
        return check_paper(paper, pdf_path=str(pdf_path), pages=pages,
                           fields_cache=Path(work_dir) / "fields.json" if work_dir else None)
    except Exception as e:                        # the check must never break the job
        return {"schema": SCHEMA, "available": False, "error": f"{type(e).__name__}: {e}",
                "trace": traceback.format_exc(limit=4), "card": None, "findings": []}
