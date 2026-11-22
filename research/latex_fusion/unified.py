"""Unified document representation and the three inputs of the experiments (E1 PDF, E2 LaTeX, E3 PDF + LaTeX).

  python unified.py <pdf_id> [--mode pdf|latex|fused|all] [--write]

Every mode yields the platform's own objects (document.Sentence, tables.Table / TableCell), so one downstream pipeline
(paperguard.consistency.check_paper: rule extraction, anchors, linker, TTG ranker, claim frames, checker) runs on all
three. `run_mode` swaps the inputs of check_paper; nothing in the platform is changed.

  pdf    the platform as it is: PDF sentences and PDF tables.
  latex  LaTeX main-body sentences and tables only (no PDF input at all; the appendix is left out because the
         published paper has none). LaTeX has no pages: a pseudo page = 1 + (offset in the flat source - start of
         the body) // 3500 characters stands in for the page prior.
  fused  PDF sentences and PDF tables (the published values and positions). In each PDF cell that the alignment
         matched exactly (exact_unique / exact_struct) the structure comes from LaTeX: row label, label parts, group
         and column header path, where LaTeX has them. Cells whose values differ, caption_only tables and PDF-only
         tables keep the PDF parse.

Each cell carries `prov`: {"pdf": {page, bbox, table, row, col}, "latex": {table_id, row, col, src}, "structure":
"latex" | "pdf"} and each sentence `prov` with its PDF page / block or LaTeX file:line, so evidence can be shown at
both places. `export` writes this as JSON (research/datasets/LatexPDF_v1/unified/<pdf_id>.<mode>.json).
"""
from __future__ import annotations

import argparse, contextlib, io, json, re, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))

import paperguard.consistency as C  # noqa: E402
from paperguard.consistency.document import Sentence, Word  # noqa: E402
from paperguard.consistency.tables import Table, TableCell, _is_number_cell  # noqa: E402

import align as A  # noqa: E402

D = ROOT / "research" / "datasets"
OUT = D / "LatexPDF_v1"
IR_DIR = Path("C:/tmp/m2v3/distant/ir")
CHARS_PER_PAGE = 3500
KIND_RULES = [("introduction", r"^\W*intro"), ("related_work", r"related|prior work|background|literature|previous"),
              ("conclusion", r"conclu|summary|future work|closing"),
              ("back", r"acknowledg|disclosure|broader impact|ethic|funding"),
              ("experiments", r"experiment|result|evaluat|ablation|benchmark|implementation|setup|comparison|stud"),
              ("discussion", r"discussion|limitation|analys"),
              ("method", r"method|approach|framework|model|propos|architecture|preliminar|formulation|overview|our")]


def section_kind(title: str) -> str:
    t = (title or "").lower()
    for kind, pat in KIND_RULES:
        if re.search(pat, t):
            return kind
    return "other"


def pseudo_page(off: int, doc: dict) -> int:
    return 1 + max(0, off - doc.get("body_start", 0)) // CHARS_PER_PAGE


# ---------------------------------------------------------------- LaTeX -> platform objects

def latex_sentences(doc: dict) -> list[Sentence]:
    top = {s["number"]: s for s in doc["sections"] if s["level"] == 1 and s["number"]}
    out = []
    for k, s in enumerate(doc["sentences"]):
        if s["in_appendix"]:
            continue
        if s["section"] == "abstract" and s["section_number"] is None:
            kind, title, label = "abstract", "Abstract", "abstract_block"
        else:
            head = top.get((s["section_number"] or "").split(".")[0])
            kind = section_kind(head["title"]) if head else ("front" if s["section_number"] is None else "other")
            title = f"{head['number']} {head['title']}" if head else (s["section"] or "")
            label = "body_text"
        page = pseudo_page(s["off"], doc)
        block = f"tex-p{s['para']}"
        w = Word(text=s["text"], bbox=[0.0, 0.0, 0.0, 0.0], page=page, block=0, line=0, order=k, label=label,
                 ir_block=block)
        st = Sentence(s["text"], page, block, label, kind, title, [(0, len(s["text"]), w)], s["index"])
        st.prov = {"latex": {**s["src"], "para": s["para"]}}
        out.append(st)
    return out


def latex_tables(doc: dict) -> list[Table]:
    parts = {t["table_id"]: t for t in doc["tables"]}
    out = []
    for g in A.latex_groups(doc):
        if g["in_appendix"] or not g["cells"]:
            continue
        first = parts[g["parts"][0]]
        num = g["number"]
        tid = f"table-{num}" if num is not None else g["id"]
        t = Table(tid, f"Table {num}" if num is not None else "Table", num, pseudo_page(first.get("off", 0), doc),
                  [0.0, 0.0, 0.0, 0.0], g["caption"], None)
        t.header_rows = first["header_rows"]
        part_ix = {pid: k for k, pid in enumerate(g["parts"])}
        for c in g["cells"]:
            v = _is_number_cell(c["text"])
            if v is None:
                continue
            p = parts[c["table_id"]]
            row = part_ix[c["table_id"]] * 1000 + c["row"]
            col = c["col"] * 4 + (3 if c.get("delta") else max(c.get("part", -1), 0))
            grid_row = p["grid"][c["row"]] if c["row"] < len(p["grid"]) else []
            tc = TableCell(v, c["text"], [0.0, 0.0, 0.0, 0.0], row, col, c["row_label"],
                           [c["group"]] if c["group"] else [], [], p.get("label_header", ""), list(c["col_header"]),
                           " ".join(x for x in grid_row if x))
            tc.label_parts = [("", x) for x in c.get("label_parts", [])]
            tc.prov = {"latex": {"table_id": c["table_id"], "row": c["row"], "col": c["col"], "part": c.get("part", -1),
                                 "src": p["src"]}, "structure": "latex"}
            t.cells.append(tc)
        t.n_rows = len({c.row for c in t.cells})
        t.n_cols = len({c.col for c in t.cells})
        out.append(t)
    return out


def latex_section_of(doc: dict):
    """Stand-in for the platform's _section_lookup: the section of the last sentence on or before a pseudo page."""
    sents = latex_sentences(doc)

    def of_page(page, bbox):
        prev = [s for s in sents if s.page <= page]
        return (prev[-1].section_kind, prev[-1].section_title) if prev else ("other", "")
    return lambda paper: of_page


# ---------------------------------------------------------------- fusion

def fuse_tables(pdf_tables: list[Table], al: dict) -> tuple[list[Table], Counter]:
    """PDF tables with LaTeX structure on the exactly aligned cells (in place); returns them and counts."""
    by = {(t.table_id, c.row, c.col): c for t in pdf_tables for c in t.cells}
    for t in pdf_tables:
        for c in t.cells:
            c.prov = {"pdf": {"page": t.page, "bbox": c.bbox, "table": t.table_id, "row": c.row, "col": c.col},
                      "structure": "pdf"}
    n = Counter()
    for m in al["cells"]:
        if m["match"] not in ("exact_unique", "exact_struct"):
            n[m["match"]] += 1
            continue
        c = by.get((m["pdf"]["table"], m["pdf"]["row"], m["pdf"]["col"]))
        if c is None:
            n["pdf_cell_missing"] += 1
            continue
        lt = m["latex"]
        changed = False
        if lt["row_label"]:
            c.row_label = lt["row_label"]
            c.label_parts = [("", lt["row_label"])]
            changed = True
        if lt["col_header"]:
            c.col_header = list(lt["col_header"])
            changed = True
        if lt.get("group"):
            c.groups = [lt["group"]]
        elif changed:
            c.groups = []                                 # the LaTeX row label already holds the group column
        c.prov["latex"] = {"table_id": lt["table_id"], "row": lt["row"], "col": lt["col"], "part": lt.get("part")}
        if changed:
            c.prov["structure"] = "latex"
            n["structure_from_latex"] += 1
        else:
            n["exact_no_latex_structure"] += 1
    return pdf_tables, n


# ---------------------------------------------------------------- running the platform on a mode

@contextlib.contextmanager
def patched(**names):
    old = {k: getattr(C, k) for k in names}
    try:
        for k, v in names.items():
            setattr(C, k, v)
        yield
    finally:
        for k, v in old.items():
            setattr(C, k, v)


def load(pid: str):
    paper = json.load(open(IR_DIR / f"{pid}.json", encoding="utf-8"))
    doc = json.load(open(OUT / "latex" / f"{pid}.json", encoding="utf-8"))
    al = json.load(open(OUT / "align" / f"{pid}.json", encoding="utf-8"))
    return paper, doc, al, str(D / "Dataset_200_Latex" / f"{pid}.pdf")


def inputs(pid: str, mode: str):
    """(sentences, tables, extra) of a mode, as check_paper would see them."""
    paper, doc, al, pdf = load(pid)
    if mode == "latex":
        return latex_sentences(doc), latex_tables(doc), {}
    from paperguard.consistency.document import words_from_pdf, attach_labels, sentences
    from paperguard.consistency.tables import build_tables
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        words = words_from_pdf(pdf)
        sents = sentences(paper, attach_labels(paper, words))
        tables = build_tables(paper, words, pdf)
    for s in sents:
        s.prov = {"pdf": {"page": s.page, "block": s.block}}
    if mode == "fused":
        tables, n = fuse_tables(tables, al)
        return sents, tables, {"fusion": dict(n)}
    return sents, tables, {}


def run_mode(pid: str, mode: str, use_ttg: bool = True, words: dict | None = None, doc: dict | None = None,
             loaded: tuple | None = None) -> dict:
    """check_paper on the inputs of `mode`. Returns the platform report (plus "fusion" counts for fused).
    `words` replaces the PDF words (pdf, fused) and `doc` the LaTeX parse (latex): an evaluation injects errors there,
    after reading, so layout and parsing stay real. `loaded` = load(pid), to skip reading the files again."""
    paper, doc0, al, pdf = loaded or load(pid)
    doc = doc if doc is not None else doc0
    word_patch = {"words_from_pdf": (lambda _p: words)} if words is not None else {}
    if mode == "pdf":
        with patched(**word_patch), contextlib.redirect_stdout(io.StringIO()):
            return C.check_paper(paper, pdf_path=pdf, use_fields=False)
    if mode == "latex":
        sents, tabs = latex_sentences(doc), latex_tables(doc)
        with patched(sentences=lambda p, b: sents, build_tables=lambda *a, **k: tabs,
                     _section_lookup=latex_section_of(doc)), contextlib.redirect_stdout(io.StringIO()):
            return C.check_paper({**paper, "blocks": [], "sections": []}, pages=[], use_fields=False)
    if mode == "fused":
        orig = C.build_tables
        info = {}

        def fused_build(paper_, words, pdf_path=None):
            tabs, n = fuse_tables(orig(paper_, words, pdf_path), al)
            info.update(n)
            return tabs
        with patched(build_tables=fused_build, **word_patch), contextlib.redirect_stdout(io.StringIO()):
            rep = C.check_paper(paper, pdf_path=pdf, use_fields=False)
        rep["fusion"] = info
        return rep
    raise ValueError(mode)


# ---------------------------------------------------------------- export

def export(pid: str, mode: str) -> dict:
    sents, tables, extra = inputs(pid, mode)

    def num(v):
        return {"value": v.value, "decimals": v.decimals, "unit": v.unit, "std": v.std}
    return {
        "pdf_id": pid, "mode": mode, **extra,
        "sentences": [{"text": s.text, "section_kind": s.section_kind, "section_title": s.section_title,
                       "page": s.page, "block": s.block, "prov": getattr(s, "prov", None)} for s in sents],
        "tables": [{"table_id": t.table_id, "label": t.label, "number": t.number, "page": t.page, "bbox": t.bbox,
                    "caption": t.caption, "n_rows": t.n_rows, "n_cols": t.n_cols,
                    "cells": [{"text": c.text, "value": num(c.value), "row": c.row, "col": c.col,
                               "row_label": c.row_label, "label_parts": c.label_parts, "groups": c.groups,
                               "col_header": c.col_header, "bbox": c.bbox, "prov": getattr(c, "prov", None)}
                              for c in t.cells]} for t in tables],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf_id")
    ap.add_argument("--mode", default="all", choices=["pdf", "latex", "fused", "all"])
    ap.add_argument("--write", action="store_true", help="write the unified documents as JSON")
    ap.add_argument("--check", action="store_true", help="also run the platform checks on each mode")
    a = ap.parse_args()
    modes = ["pdf", "latex", "fused"] if a.mode == "all" else [a.mode]
    for m in modes:
        u = export(a.pdf_id, m)
        cells = [c for t in u["tables"] for c in t["cells"]]
        print(f"{m:6s} sentences {len(u['sentences']):4d} tables {len(u['tables']):3d} cells {len(cells):5d} "
              f"no_row_label {sum(1 for c in cells if not c['row_label']):4d} "
              f"no_col_header {sum(1 for c in cells if not c['col_header']):4d} {u.get('fusion', '')}")
        if a.write:
            (OUT / "unified").mkdir(exist_ok=True)
            (OUT / "unified" / f"{a.pdf_id}.{m}.json").write_text(json.dumps(u, ensure_ascii=False), encoding="utf-8")
        if a.check:
            rep = run_mode(a.pdf_id, m)
            print("       ", {k: rep["summary"].get(k) for k in ("n_claims", "n_supported", "n_contradiction",
                                                                  "n_needs_review", "n_text_claims", "n_table_claims")
                           if k in rep["summary"]}, "keys:", sorted(rep["summary"])[:14])


if __name__ == "__main__":
    main()
