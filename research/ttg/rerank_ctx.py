"""Context re-ranking on top of cached cell-ranker scores (no model, no LLM).

The cell ranker is value-blind and sees one sentence. About half of its top-1 errors pick a cell of the wrong table.
This step adds cheap features that are known from the paper and adds them to the cell score:
  page    -min(|page of the sentence - page of the table caption|, 4)   (-2 when the caption page is unknown)
  ours    the row names the proposed method ("Ours", "proposed", ...) and the text says "our" / "we" / "proposed"
  colext  the cell is the largest or smallest value of its column (papers mostly quote the best numbers)
  rowlex  a word of the row label also appears in the sentence or the previous sentence
  collex  a word of the column path also appears there
score = z(cell_logit) + w . features (z = per-mention z-score). The weights are chosen on dev_natural link@1, then the decision parameters
(eval_combo grid, including the optional one-digit misprint rule) on dev_natural. Test sets are scored only with
--test, and only for the configuration chosen on dev.

Steps:
  python rerank_ctx.py context --out runs/ctx.json            # sentences + caption pages of the eval papers
  python rerank_ctx.py eval --scores <eval_combo out dir> --ctx runs/ctx.json [--test]
The context step re-runs the sentence splitter of build_pairs.py, so sentence indices match the mention ids.
Paper IR: --ir (default C:/tmp/m2v3/distant/ir, see TTG_v1/README.md); PDFs: datasets/LNCS_Springer.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import itertools
import json
import os
import re
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.environ.get("PG_SRC", str(HERE.parents[1] / "platform" / "backend" / "src")))
os.environ.setdefault("TTG_BAL", "TTG_balanced_v2")
os.environ.setdefault("TTG_CELLS", "cells_v2.jsonl")
import eval_combo as E  # noqa: E402
from paperguard.consistency.numbers import parse_number  # noqa: E402
from paperguard.consistency.vocab import OURS_LABEL_RE  # noqa: E402

DEV = ["dev_natural", "eval_excluded_v2_strong", "eval_excluded_v2_medium", "eval_excluded_v2_none"]
TEST = ["test_natural", "eval_test_strong", "eval_test_medium", "eval_test_none"]
FEATS = ("page", "ours", "colext", "rowlex", "collex")
GRID = list(itertools.product([1, 2, 3, 4], [0, 0.5, 1, 2], [0, 0.5, 1], [0, 0.5, 1, 2], [0, 0.5, 1]))
REF = re.compile(r"\b(?:Tables?|Tab\.?)\s*(\d+)((?:\s*(?:,|and|&|–|-)\s*\d+)*)", re.I)
TOK = re.compile(r"[a-z][a-z0-9\-]+")
STOP = set("the and for with our are was were that this from than all its which on of in to by as at is be or an a".split())
WE = re.compile(r"\b(?:our|ours|we|proposed)\b", re.I)
PDF_DIR = HERE.parent / "datasets" / "LNCS_Springer"


# ---------------------------------------------------------------- context
def _refs(text):
    out = []
    for m in REF.finditer(text):
        out.append(m.group(1))
        out += re.findall(r"\d+", m.group(2) or "")
    return out


def _one(args):
    pid, ir_dir = args
    from paperguard.consistency.document import attach_labels, sentences, words_from_pdf
    ir = json.load(open(Path(ir_dir) / f"{pid}.json", encoding="utf-8"))
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        sents = sentences(ir, attach_labels(ir, words_from_pdf(str(PDF_DIR / f"{pid}.pdf"))))
    caps = {}
    for c in ir.get("captions", []):
        if c.get("kind") == "table" and c.get("number") is not None:
            caps.setdefault(str(c["number"]), c["page"])
    return pid, {"sents": [[s.section_kind, s.section_title, s.page, _refs(s.text)] for s in sents], "table_page": caps}


def context(a):
    pids = sorted({json.loads(l)["pid"] for s in DEV + TEST if (E.BAL / f"{s}.jsonl").exists()
                   for l in open(E.BAL / f"{s}.jsonl", encoding="utf-8")})
    with ProcessPoolExecutor(a.workers) as ex:
        res = dict(ex.map(_one, [(p, a.ir) for p in pids]))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(a.out, "w", encoding="utf-8"))
    print("papers", len(res))


# ---------------------------------------------------------------- features
def _toks(s):
    return {t for t in TOK.findall((s or "").lower()) if t not in STOP and len(t) > 2}


class Features:
    def __init__(self, ctx, cells):
        self.ctx, self.cells = ctx, cells
        self.num = {k: parse_number(c["value_text"]) for k, c in cells.items()}
        self.tlabel = {(c["pid"], c["table_id"]): c["table_label"] for c in cells.values()}
        col = defaultdict(list)
        for k, c in cells.items():
            if self.num[k] is not None:
                col[(c["pid"], c["table_id"], c["col"])].append(self.num[k].value)
        self.ext = {}
        for k, c in cells.items():
            v = col[(c["pid"], c["table_id"], c["col"])]
            self.ext[k] = float(self.num[k] is not None and len(v) > 2 and self.num[k].value in (max(v), min(v)))

    def table_page(self, pid, tid, page):
        m = re.search(r"(\d+)", self.tlabel.get((pid, tid), ""))
        p = self.ctx[pid]["table_page"].get(m.group(1)) if m else None
        return -min(abs(p - page), 4) if p is not None else -2.0

    def __call__(self, m, cell_ids):
        st = _toks(m["text"]) | _toks(m.get("prev", ""))
        we = bool(WE.search(m["text"] + " " + (m.get("prev") or "")))
        tp = {}
        out = []
        for cid in cell_ids:
            c = self.cells.get(cid, {})
            tid = cid.split("#", 1)[1].split(":")[0]
            if tid not in tp:
                tp[tid] = self.table_page(m["pid"], tid, m["page"])
            rp, cp = c.get("row_path", []), c.get("col_path", [])
            out.append((tp[tid], float(we and bool(OURS_LABEL_RE.search(" ".join(rp)))), self.ext.get(cid, 0.0),
                        float(bool(rp and _toks(rp[-1]) & st)), float(bool(_toks(" ".join(cp)) & st))))
        return out


def zscore(x):
    mu = sum(x) / len(x)
    sd = (sum((v - mu) ** 2 for v in x) / len(x)) ** 0.5 or 1.0
    return [(v - mu) / sd for v in x]


def rerank(rows, fv, w):
    """eval_combo rows with cell_scores += w . features (table term folded in already: alpha must then be 0)."""
    return [dict(r, cell_scores=[s + sum(a * b for a, b in zip(w, f)) for s, f in zip(r["cell_scores"], fv[r["mention_id"]])],
                 tables=[], table_scores=[]) for r in rows]


def report(rr, cnum, p):
    lm = E.link_metrics(rr, 0.0)
    vm = E.value_metrics(rr, cnum, 0.0, p)
    return {**lm, "A": vm["A_false_flag"], "B": vm["B_caught_gold"], "B_wrong_cell": vm["B_flag_wrong_cell"],
            "C": vm["C_false_alarm"], "n_ABC": vm["n"]}


def evaluate(a):
    sets = DEV + (TEST if a.test else [])
    scores = Path(a.scores)
    raw = {s: json.load(open(scores / f"scores_{s}.json", encoding="utf-8")) for s in sets}
    ment = {json.loads(l)["mention_id"]: json.loads(l) for s in sets for l in open(E.BAL / f"{s}.jsonl", encoding="utf-8")}
    cells = {json.loads(l)["cell_id"]: json.loads(l) for l in open(E.DS / "TTG_v1" / E.CELLS, encoding="utf-8")}
    feat = Features(json.load(open(a.ctx, encoding="utf-8")), cells)
    cnum = feat.num
    # fold alpha * log_softmax(table) into the cell scores, then z-score them per mention so that the feature
    # weights mean the same for every paper
    for s in sets:
        raw[s] = [dict(r, cell_scores=zscore(E.combined_scores(r, a.alpha))) for r in raw[s]]
    fv = {r["mention_id"]: feat(ment[r["mention_id"]], r["cells"]) for s in sets for r in raw[s]}

    tune = {w: E.link_metrics(rerank(raw["dev_natural"], fv, w), 0.0) for w in GRID}
    w = max(GRID, key=lambda w: (tune[w]["link@1"], tune[w]["link@5"], -sum(w)))
    dev = rerank(raw["dev_natural"], fv, w)
    grid = list(itertools.product([1, 2, 3, 5], [0.5, 1.0, 2.0, 3.0, 5.0, 99.0], [False, True], E.ELSEWHERE_MODES,
                                  [False, True]))
    scored = [(p, E.value_metrics(dev, cnum, 0.0, p)) for p in grid]
    ok = [(p, m) for p, m in scored if m["A_false_flag"] <= 0.05 and m["C_false_alarm"] <= 0.03]
    p = max(ok or scored, key=lambda pm: (pm[1]["B_caught_gold"], -pm[1]["A_false_flag"]))[0]

    res = {"weights": dict(zip(FEATS, w)), "alpha": a.alpha,
           "decision_params": dict(zip(("max_rank", "max_margin", "allow_review", "elsewhere", "one_digit"), p)),
           "sets": {"dev_natural (tuning)": report(dev, cnum, p)}}
    pairs = [("excluded_v2", "eval_excluded_v2_strong", "eval_excluded_v2_none"),
             ("excluded_v2_medium", "eval_excluded_v2_medium", "eval_excluded_v2_none")]
    if a.test:
        pairs += [("eval_test_strong (auto labels)", "eval_test_strong", "eval_test_none"),
                  ("eval_test_medium (auto labels)", "eval_test_medium", "eval_test_none")]
        res["sets"]["test_natural"] = report(rerank(raw["test_natural"], fv, w), cnum, p)
    for name, pos, none in pairs:
        res["sets"][name] = report(rerank(raw[pos] + raw[none], fv, w), cnum, p)
    hv = E.human_rows({r["mention_id"]: r for s in ("eval_excluded_v2_strong", "eval_excluded_v2_medium",
                                                     "eval_excluded_v2_none") for r in rerank(raw[s], fv, w)})
    if hv:
        res["sets"]["human_verified_v2"] = report(hv, cnum, p)
    print(json.dumps(res, indent=1))
    if a.out:
        json.dump(res, open(a.out, "w", encoding="utf-8"), indent=1)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("context")
    c.add_argument("--out", required=True)
    c.add_argument("--ir", default=r"C:\tmp\m2v3\distant\ir")
    c.add_argument("--workers", type=int, default=6)
    e = sub.add_parser("eval")
    e.add_argument("--scores", required=True, help="eval_combo --out dir with scores_<set>.json")
    e.add_argument("--ctx", required=True)
    e.add_argument("--alpha", type=float, default=0.0, help="table-ranker weight already chosen by eval_combo")
    e.add_argument("--test", action="store_true", help="also score the test sets (run once, on the final config)")
    e.add_argument("--out")
    a = ap.parse_args()
    context(a) if a.cmd == "context" else evaluate(a)


if __name__ == "__main__":
    main()
