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
        # FactTagger runs in the background after the job (api/jobs.py) unless facttagger.background is false,
        # so a paper is ready as fast as LayoutNet allows; the rule-based result is shown meanwhile.
        bg = bool((ccfg.get("facttagger") or {}).get("background", True))
        cons = run_consistency(paper_ir_to_json(ir), pdf_path, doc.pages, work_dir, ccfg, use_facttagger=not bg)
    timings["consistency_ms"] = round((time.perf_counter() - t) * 1000, 1)

    t = time.perf_counter()                       # offline part of Check References (no network)
    refs = None if report.get("rejected") else offline_check(ir)
    timings["references_ms"] = round((time.perf_counter() - t) * 1000, 1)
    timings["total_ms"] = round((time.perf_counter() - t_all) * 1000, 1)
    timings["pages"] = doc.n_pages
    timings["ms_per_page"] = round(timings["total_ms"] / max(doc.n_pages, 1), 1)
    return {"paper": paper_ir_to_json(ir), "format": report, "references": refs, "consistency": cons,
            "timings": timings}


def run_consistency(paper: dict, pdf_path, pages=None, work_dir=None, cfg: dict | None = None,
                    use_facttagger: bool = True) -> dict:
    """Module ② on one paper. Writes the FactTagger input word table into <job>/facttagger/input/ and, when configured,
    runs FactTagger (cfg.facttagger_command) so its fact.json in <job>/facttagger/output/ is used. Never raises."""
    import shlex
    import subprocess
    import traceback

    from .consistency import check_paper
    from .consistency.document import attach_labels, words_from_pages, words_from_pdf
    from .consistency.facttagger import export_word_table

    cfg = cfg or {}
    try:
        ftdir = None
        if work_dir:
            ftdir = Path(work_dir) / "facttagger"
            out_dir = ftdir / "output"
            if cfg.get("export_facttagger_input", True):
                words = words_from_pages(pages) if pages is not None else words_from_pdf(str(pdf_path))
                attach_labels(paper, words)
                pid = Path(paper.get("file_name") or "paper").stem
                csv_p = ftdir / "input" / f"{pid}_words.csv"
                export_word_table(paper, words, csv_p, pid)
                if use_facttagger and not any(out_dir.rglob("*_fact.json")):
                    try:
                        from .consistency.facttagger_engine import get_engine
                        eng = get_engine(cfg)
                        if eng is not None:
                            out_dir.mkdir(parents=True, exist_ok=True)
                            eng.predict(str(csv_p), str(out_dir), pid)
                    except Exception:
                        traceback.print_exc()          # FactTagger lỗi thì vẫn chạy bằng luật
                cmd = cfg.get("facttagger_command")
                if use_facttagger and cmd and not any(out_dir.rglob("*_fact.json")):
                    out_dir.mkdir(parents=True, exist_ok=True)
                    full = cmd.format(words_csv=str(csv_p), pdf=str(pdf_path), out_dir=str(out_dir), paper_id=pid)
                    subprocess.run(shlex.split(full, posix=os.name != "nt"), timeout=int(cfg.get("facttagger_timeout_s", 600)),
                                   check=False, capture_output=True)
        return check_paper(paper, pdf_path=str(pdf_path), pages=pages, facttagger_dir=ftdir / "output" if ftdir else None,
                           source=cfg.get("source", "auto"))
    except Exception as e:                        # the check must never break the job
        return {"schema": "pg-model3-consistency-1.0", "error": f"{type(e).__name__}: {e}",
                "trace": traceback.format_exc(limit=4), "findings": [], "summary": None}
