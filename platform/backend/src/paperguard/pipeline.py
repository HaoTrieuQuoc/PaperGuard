"""PDF -> parse -> LayoutNet -> PaperIR -> Check Format, with per-stage timings.

Later modules (Consistency, References, Memory) plug in after the PaperIR stage and read the same IR.
"""
from __future__ import annotations

import time
from pathlib import Path

from .format_engine.core import run_rules
from .ir.builder import build_paper_ir, paper_ir_to_json
from .parsing.document import parse_document
from .references import offline_check

STAGES = ["parse", "layout", "structure", "format"]


def run_pipeline(pdf_path: str | Path, engine, template: dict, pool=None, on_stage=None) -> dict:
    timings = {}

    def stage(name):
        if on_stage:
            on_stage(name)
        return time.perf_counter()

    t_all = time.perf_counter()
    t = stage("parse")
    doc = parse_document(str(pdf_path), pool)
    timings["parse_ms"] = round((time.perf_counter() - t) * 1000, 1)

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

    t = time.perf_counter()                       # offline part of Check References (no network)
    refs = None if report.get("rejected") else offline_check(ir)
    timings["references_ms"] = round((time.perf_counter() - t) * 1000, 1)
    timings["total_ms"] = round((time.perf_counter() - t_all) * 1000, 1)
    timings["pages"] = doc.n_pages
    timings["ms_per_page"] = round(timings["total_ms"] / max(doc.n_pages, 1), 1)
    return {"paper": paper_ir_to_json(ir), "format": report, "references": refs, "timings": timings}
