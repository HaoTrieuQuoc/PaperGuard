"""Parse every paired LaTeX source and measure how much of the PDF it covers (no labels needed).

  python run_parse.py [--pairs research/datasets/LatexPDF_v1/pairs.jsonl] [--ir C:/tmp/m2v3/distant/ir]

Writes <out>/latex/<pdf_id>.json and <out>/parse_stats.json.

Coverage, per paper:
  table_numbers_found   share of the decimal numbers printed in the PDF's table regions (IR table captions +
                        layout) that occur as a parsed LaTeX table cell; the PDF side uses the platform's table
                        parser, so this is "PDF table cell has a LaTeX twin with the same text".
  body_numbers_found    share of decimal numbers in the PDF body (before References) found in LaTeX cells or
                        sentences; the version-drift ceiling is pairs.jsonl's pdf_numbers_in_latex.
  table_count           LaTeX tables (main body, with a caption) vs table captions in the PDF IR.
"""
import argparse, contextlib, io, json, re, statistics as st, sys, time, traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))
D = ROOT / "research" / "datasets"
NUM = re.compile(r"(?<![\d.])\d+\.\d+(?![\d.])")


def norm_num(t: str) -> str | None:
    m = NUM.search(t.replace("−", "-"))
    return m.group(0) if m else None


def one(args):
    pair, out_dir, ir_dir = args
    from pglatex import parse_source
    import fitz
    pid, lid = pair["pdf_id"], pair["latex_id"]
    res = {"pdf_id": pid, "latex_id": lid, "split": pair["split"]}
    t0 = time.time()
    try:
        doc = parse_source(D / "Latex" / lid)
    except Exception:
        res["error"] = traceback.format_exc(limit=3)
        return res
    res["seconds"] = round(time.time() - t0, 2)
    if "error" in doc:
        res["error"] = doc["error"]
        return res
    doc["pdf_id"] = pid
    (out_dir / f"{pid}.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")

    tabs = doc["tables"]
    main_tabs = [t for t in tabs if not t["in_appendix"]]
    cell_nums = {norm_num(c["text"]) for t in tabs for c in t["cells"]} - {None}
    sent_nums = {n for s in doc["sentences"] for n in NUM.findall(s["text"])}
    res.update({"main": doc["main"], "missing_inputs": len(doc["missing_inputs"]), "tables": len(tabs),
                "tables_main": len({t["number"] for t in main_tabs if t["number"] is not None}),
                "tables_appendix": len([t for t in tabs if t["in_appendix"]]),
                "cells": sum(len(t["cells"]) for t in tabs),
                "cells_no_row_label": sum(1 for t in tabs for c in t["cells"] if not c["row_label"]),
                "cells_no_col_header": sum(1 for t in tabs for c in t["cells"] if not c["col_header"]),
                "figures": len(doc["figures"]), "equations": len(doc["equations"]),
                "sentences": len(doc["sentences"]), "sections": len(doc["sections"])})

    with fitz.open(D / "Dataset_200_Latex" / f"{pid}.pdf") as d:
        body = []
        for pg in d:
            t = pg.get_text("text")
            body.append(t)
            if re.search(r"(?m)^\s*References\s*$", t):
                break
    pdf_body = set(NUM.findall(" ".join(body)))
    res["body_numbers"] = len(pdf_body)
    res["body_numbers_found"] = round(len(pdf_body & (cell_nums | sent_nums)) / len(pdf_body), 3) if pdf_body else None

    try:
        from paperguard.consistency.document import words_from_pdf
        from paperguard.consistency.tables import build_tables
        ir = json.load(open(Path(ir_dir) / f"{pid}.json", encoding="utf-8"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            words = words_from_pdf(str(D / "Dataset_200_Latex" / f"{pid}.pdf"))
            ptabs = build_tables(ir, words, str(D / "Dataset_200_Latex" / f"{pid}.pdf"))
        pdf_cells = [norm_num(c.text) for t in ptabs for c in t.cells]
        pdf_cells = [x for x in pdf_cells if x]
        res["pdf_table_captions"] = len({str(c.get("number")) for c in ir.get("captions", [])
                                         if c.get("kind") == "table" and c.get("number") is not None})
        res["pdf_table_cells"] = len(pdf_cells)
        res["table_numbers_found"] = round(sum(x in cell_nums for x in pdf_cells) / len(pdf_cells), 3) if pdf_cells else None
    except Exception:
        res["pdf_error"] = traceback.format_exc(limit=2)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", default=str(D / "LatexPDF_v1" / "pairs.jsonl"))
    ap.add_argument("--ir", default="C:/tmp/m2v3/distant/ir")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    pairs = [json.loads(l) for l in open(a.pairs, encoding="utf-8")]
    if a.limit:
        pairs = pairs[:a.limit]
    out_dir = Path(a.pairs).parent / "latex"
    out_dir.mkdir(exist_ok=True)
    rows = []
    with ProcessPoolExecutor(a.workers) as ex:
        for r in ex.map(one, [(p, out_dir, a.ir) for p in pairs], chunksize=2):
            rows.append(r)
    ok = [r for r in rows if "error" not in r]
    errs = [r for r in rows if "error" in r]

    def med(k, rs=ok):
        v = [r[k] for r in rs if r.get(k) is not None]
        return round(st.median(v), 3) if v else None

    def tot(k):
        return sum(r.get(k, 0) or 0 for r in ok)
    drift = {json.loads(l)["pdf_id"]: json.loads(l)["pdf_numbers_in_latex"] for l in open(a.pairs, encoding="utf-8")}
    summary = {
        "papers": len(rows), "parsed": len(ok), "errors": [(r["pdf_id"], r["error"][-300:]) for r in errs],
        "tables": tot("tables"), "tables_appendix": tot("tables_appendix"), "cells": tot("cells"),
        "cells_no_row_label": tot("cells_no_row_label"), "cells_no_col_header": tot("cells_no_col_header"),
        "figures": tot("figures"), "equations": tot("equations"), "sentences": tot("sentences"),
        "median_seconds": med("seconds"),
        "table_count_equal": sum(1 for r in ok if r.get("pdf_table_captions") is not None
                                 and r["tables_main"] == r["pdf_table_captions"]),
        "table_count_known": sum(1 for r in ok if r.get("pdf_table_captions") is not None),
        "median_table_numbers_found": med("table_numbers_found"),
        "median_body_numbers_found": med("body_numbers_found"),
        "median_body_ceiling_raw_tex": round(st.median(v for v in drift.values() if v is not None), 3),
        "papers_table_numbers_found_below_0.8": sorted((r["pdf_id"], r["table_numbers_found"]) for r in ok
                                                       if r.get("table_numbers_found") is not None
                                                       and r["table_numbers_found"] < 0.8),
    }
    json.dump({"summary": summary, "per_paper": rows}, open(Path(a.pairs).parent / "parse_stats.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != "papers_table_numbers_found_below_0.8"}, indent=1))
    print("papers with table_numbers_found < 0.8:", len(summary["papers_table_numbers_found_below_0.8"]))


if __name__ == "__main__":
    main()
