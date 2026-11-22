"""Document alignment: match the LaTeX parse (pglatex) of a paper with the platform's PDF parse.

  python align.py [--split dev] [--limit N] [--workers 6]

Per paper it writes research/datasets/LatexPDF_v1/align/<pdf_id>.json, and align_stats.json for the run.

Tables
  The LaTeX tabular parts of one float (same number and caption) form one LaTeX table. A pair (LaTeX table, PDF table)
  is scored with:
    containment = |shared value keys| / min(|LaTeX keys|, |PDF keys|)   (multisets of numbers as printed)
    caption     = token Jaccard of the two captions
    number      = same table number (main body only)
  Pairs are taken greedily by containment + 0.5 caption + 0.2 number.
  Status:
    "aligned"       containment >= 0.3 with at least 3 shared values (or all values of a small table);
    "caption_only"  the captions agree (>= 0.5) but the values do not: version drift, or a table without text;
    LaTeX tables left over are "latex_only" (usually supplementary), PDF tables left over are "pdf_only".

Cells (aligned tables only)
  1. exact_unique: the value key occurs once in each table.
  2. Row and column maps are voted from those anchors: PDF row -> LaTeX (part, row), PDF col -> LaTeX (part, col, k).
  3. exact_struct: a repeated value is resolved by the maps (the candidate in the mapped row and/or column).
  4. position: the maps point at a LaTeX cell whose value differs. This is drift or a parse error, and is reported
     as value_differs; it is never used as a match.

Sentences
  Each LaTeX sentence gets its best PDF sentence. Both are normalised (citations dropped, lower case, alphanumerics
  only); candidates share a word 4-gram; the score is difflib's ratio. ">= 0.85" is aligned, "0.6-0.85" fuzzy.

Structure agreement (silver, not ground truth): for exact cells, the token F1 between the PDF row label and the LaTeX
row label, and between the PDF and LaTeX column header paths.
"""
from __future__ import annotations

import argparse, contextlib, io, json, re, statistics as st, sys, traceback
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))
D = ROOT / "research" / "datasets"
OUT = D / "LatexPDF_v1"
KEY_RE = re.compile(r"[-−]?\d[\d,]*(?:\.\d+)?|[-−]?\.\d+")
WORD = re.compile(r"[a-z][a-z0-9]{2,}")
CITE = re.compile(r"\[(?:CITE|\d+(?:\s*[,–-]\s*\d+)*)\]")


# ---------------------------------------------------------------- keys and text similarity

def vkey(text: str) -> str | None:
    """The number as printed: "−1.40%" -> "-1.40"; "1,250" -> "1250". None for missing marks."""
    m = KEY_RE.search(re.sub(r"(\d)\s*\.\s*(\d)", r"\1.\2", text or ""))     # "51 . 55" from PDF pieces
    if not m:
        return None
    k = m.group(0).replace("−", "-").replace(",", "")
    return ("-0" + k[1:] if k.startswith("-.") else "0" + k if k.startswith(".") else k)


def toks(s: str) -> set[str]:
    return set(WORD.findall(CITE.sub(" ", s or "").lower()))


def jacc(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def tf1(a: str, b: str) -> float:
    ta = re.findall(r"[a-z0-9]+", CITE.sub(" ", a or "").lower())
    tb = re.findall(r"[a-z0-9]+", CITE.sub(" ", b or "").lower())
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0
    common = sum((Counter(ta) & Counter(tb)).values())
    if not common:
        return 0.0
    p, r = common / len(ta), common / len(tb)
    return 2 * p * r / (p + r)


def norm_sent(s: str) -> str:
    s = CITE.sub(" ", s).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


# ---------------------------------------------------------------- loading

def load_pdf(pid: str, ir_dir: str):
    from paperguard.consistency.document import words_from_pdf, attach_labels, sentences
    from paperguard.consistency.tables import build_tables
    ir = json.load(open(Path(ir_dir) / f"{pid}.json", encoding="utf-8"))
    pdf = str(D / "Dataset_200_Latex" / f"{pid}.pdf")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        words = words_from_pdf(pdf)
        sents = sentences(ir, attach_labels(ir, words))
        tables = build_tables(ir, words, pdf)
    return sents, tables


def latex_groups(doc: dict) -> list[dict]:
    """LaTeX tabular parts of one float -> one table: {"id", "number", "caption", "in_appendix", "parts", "cells"}."""
    groups: dict[tuple, dict] = {}
    for t in doc["tables"]:
        k = (t["number"] if t["number"] is not None else t["table_id"], t["caption"])
        g = groups.setdefault(k, {"id": f"tex-{t['number']}" if t["number"] is not None else t["table_id"],
                                  "number": t["number"], "caption": t["caption"] or "", "in_appendix": t["in_appendix"],
                                  "parts": [], "cells": [], "src": t["src"]})
        g["parts"].append(t["table_id"])
        for c in t["cells"]:
            if c["missing"]:
                continue
            g["cells"].append({**c, "table_id": t["table_id"], "key": vkey(c["text"])})
    return list(groups.values())


# ---------------------------------------------------------------- tables

def table_pairs(lgroups: list[dict], ptabs: list) -> tuple[list[dict], list, list]:
    pk = [Counter(k for k in (vkey(c.text) for c in t.cells) if k) for t in ptabs]
    lk = [Counter(c["key"] for c in g["cells"] if c["key"]) for g in lgroups]
    cand = []
    for i, g in enumerate(lgroups):
        for j, t in enumerate(ptabs):
            inter = sum((lk[i] & pk[j]).values())
            small = min(sum(lk[i].values()), sum(pk[j].values()))
            cont = inter / small if small else 0.0
            cap = jacc(toks(g["caption"]), toks(t.caption))
            num = (not g["in_appendix"] and g["number"] is not None and str(g["number"]) == str(t.number))
            if inter == 0 and cap < 0.5:
                continue
            cand.append((cont + 0.5 * cap + 0.2 * num, i, j, cont, cap, num, inter, small))
    cand.sort(reverse=True)
    used_l, used_p, pairs = set(), set(), []
    for score, i, j, cont, cap, num, inter, small in cand:
        if i in used_l or j in used_p:
            continue
        if cont >= 0.3 and inter >= min(3, small):
            status = "aligned"
        elif cap >= 0.5:
            status = "caption_only"
        else:
            continue
        used_l.add(i)
        used_p.add(j)
        pairs.append({"latex": i, "pdf": j, "status": status, "containment": round(cont, 3),
                      "caption_sim": round(cap, 3), "same_number": num, "shared_values": inter})
    return pairs, [i for i in range(len(lgroups)) if i not in used_l], [j for j in range(len(ptabs)) if j not in used_p]


# ---------------------------------------------------------------- cells

def _lpos(c):
    return (c["table_id"], c["row"]), (c["table_id"], c["col"], c.get("part", -1))


def align_cells(g: dict, t) -> list[dict]:
    lcells = [c for c in g["cells"] if c["key"]]
    by_key = defaultdict(list)
    for c in lcells:
        by_key[c["key"]].append(c)
    pcells = [(c, vkey(c.text)) for c in t.cells]
    pcount = Counter(k for _, k in pcells if k)
    match: dict[int, tuple[dict, str]] = {}
    for n, (c, k) in enumerate(pcells):
        if k and pcount[k] == 1 and len(by_key.get(k, [])) == 1:
            match[n] = (by_key[k][0], "exact_unique")
    rows, cols = defaultdict(Counter), defaultdict(Counter)
    for n, (lc, _) in match.items():
        pc = pcells[n][0]
        r, col = _lpos(lc)
        rows[pc.row][r] += 1
        cols[pc.col][col] += 1

    def best(cnt):
        if not cnt:
            return None
        (v, a), total = cnt.most_common(1)[0], sum(cnt.values())
        return v if a / total >= 0.5 else None
    rmap = {r: best(v) for r, v in rows.items()}
    cmap = {c: best(v) for c, v in cols.items()}
    used = {id(lc) for lc, _ in match.values()}
    for n, (c, k) in enumerate(pcells):
        if n in match or not k or k not in by_key:
            continue
        want_r, want_c = rmap.get(c.row), cmap.get(c.col)
        scored = []
        for lc in by_key[k]:
            if id(lc) in used:
                continue
            r, col = _lpos(lc)
            scored.append(((r == want_r) + (col == want_c), lc))
        scored.sort(key=lambda x: -x[0])
        if scored and scored[0][0] >= 1 and (len(scored) == 1 or scored[1][0] < scored[0][0]):
            match[n] = (scored[0][1], "exact_struct")
            used.add(id(scored[0][1]))
    # the maps again, now from every exact match, to place the cells whose values differ
    rows, cols = defaultdict(Counter), defaultdict(Counter)
    for n, (lc, _) in match.items():
        r, col = _lpos(lc)
        rows[pcells[n][0].row][r] += 1
        cols[pcells[n][0].col][col] += 1
    rmap = {r: best(v) for r, v in rows.items()}
    cmap = {c: best(v) for c, v in cols.items()}
    at = {_lpos(lc): lc for lc in lcells}
    out = []
    for n, (c, k) in enumerate(pcells):
        pdf = {"table": t.table_id, "row": c.row, "col": c.col, "text": c.text, "bbox": c.bbox, "page": t.page,
               "row_label": c.row_label, "col_header": c.col_header}
        if n in match:
            lc, how = match[n]
            out.append({"pdf": pdf, "latex": _lout(lc), "match": how})
            continue
        r, col = rmap.get(c.row), cmap.get(c.col)
        lc = at.get((r, col)) if r and col else None
        if lc is not None and id(lc) not in used and k:
            out.append({"pdf": pdf, "latex": _lout(lc), "match": "position", "value_differs": True})
        else:
            out.append({"pdf": pdf, "latex": None, "match": "none"})
    return out


def _lout(c):
    return {k: c.get(k) for k in ("table_id", "row", "col", "part", "text", "row_label", "col_header", "group", "bold",
                                  "underline")}


# ---------------------------------------------------------------- sentences

def align_sentences(lsents: list[dict], psents: list) -> list[dict]:
    pn = [norm_sent(s.text) for s in psents]
    index = defaultdict(set)
    for j, s in enumerate(pn):
        w = s.split()
        for k in range(max(1, len(w) - 3)):
            index[" ".join(w[k:k + 4])].add(j)
    out = []
    for i, ls in enumerate(lsents):
        a = norm_sent(ls["text"])
        w = a.split()
        cand = Counter()
        for k in range(max(1, len(w) - 3)):
            for j in index.get(" ".join(w[k:k + 4]), ()):
                cand[j] += 1
        best, bj = 0.0, None
        for j, _ in cand.most_common(8):
            sm = SequenceMatcher(None, a, pn[j], autojunk=False)
            if sm.real_quick_ratio() <= best or sm.quick_ratio() <= best:
                continue
            r = sm.ratio()
            if r > best:
                best, bj = r, j
        status = "aligned" if best >= 0.85 else "fuzzy" if best >= 0.6 else "none"
        out.append({"latex": i, "pdf": bj if status != "none" else None, "ratio": round(best, 3), "status": status})
    return out


# ---------------------------------------------------------------- one paper

def align_paper(pid: str, ir_dir: str) -> dict:
    doc = json.load(open(OUT / "latex" / f"{pid}.json", encoding="utf-8"))
    psents, ptabs = load_pdf(pid, ir_dir)
    lg = latex_groups(doc)
    pairs, lonly, ponly = table_pairs(lg, ptabs)
    tables, cells = [], []
    for p in pairs:
        g, t = lg[p["latex"]], ptabs[p["pdf"]]
        entry = {**p, "latex": g["id"], "latex_parts": g["parts"], "latex_number": g["number"],
                 "latex_in_appendix": g["in_appendix"], "pdf": t.table_id, "pdf_label": t.label, "pdf_page": t.page,
                 "latex_cells": len(g["cells"]), "pdf_cells": len(t.cells)}
        if p["status"] == "aligned":
            cs = align_cells(g, t)
            entry["cell_matches"] = dict(Counter(c["match"] for c in cs))
            cells += cs
        tables.append(entry)
    tables += [{"latex": lg[i]["id"], "latex_number": lg[i]["number"], "latex_in_appendix": lg[i]["in_appendix"],
                "status": "latex_only", "latex_cells": len(lg[i]["cells"])} for i in lonly]
    tables += [{"pdf": ptabs[j].table_id, "pdf_label": ptabs[j].label, "status": "pdf_only",
                "pdf_cells": len(ptabs[j].cells)} for j in ponly]
    sents = align_sentences(doc["sentences"], psents)
    return {"pdf_id": pid, "latex_id": doc["latex_id"], "tables": tables, "cells": cells, "sentences": sents,
            "pdf_sentences": len(psents)}


def summarize(res: dict) -> dict:
    t, c, s = res["tables"], res["cells"], res["sentences"]
    exact = [x for x in c if x["match"] in ("exact_unique", "exact_struct")]
    pdf_cells_aligned_tables = len(c)
    pdf_cells_all = sum(x.get("pdf_cells", 0) for x in t if "pdf" in x)
    main_l = [x for x in t if "latex" in x and not x.get("latex_in_appendix")]
    return {
        "pdf_tables": sum(1 for x in t if "pdf" in x),
        "pdf_tables_aligned": sum(1 for x in t if x["status"] == "aligned"),
        "pdf_tables_caption_only": sum(1 for x in t if x["status"] == "caption_only"),
        "pdf_only": sum(1 for x in t if x["status"] == "pdf_only"),
        "latex_main_tables": len(main_l), "latex_main_unaligned": sum(1 for x in main_l if x["status"] == "latex_only"),
        "latex_appendix_aligned": sum(1 for x in t if x.get("latex_in_appendix") and x["status"] == "aligned"),
        "pdf_cells": pdf_cells_all, "pdf_cells_in_aligned_tables": pdf_cells_aligned_tables,
        "cells_exact_unique": sum(1 for x in c if x["match"] == "exact_unique"),
        "cells_exact_struct": sum(1 for x in c if x["match"] == "exact_struct"),
        "cells_position_value_differs": sum(1 for x in c if x["match"] == "position"),
        "cells_none": sum(1 for x in c if x["match"] == "none"),
        "row_label_f1": [round(tf1(x["pdf"]["row_label"], x["latex"]["row_label"]), 3) for x in exact],
        "col_header_f1": [round(tf1(" ".join(x["pdf"]["col_header"]), " ".join(x["latex"]["col_header"] or [])), 3)
                          for x in exact],
        "latex_sentences": len(s), "pdf_sentences": res["pdf_sentences"],
        "sent_aligned": sum(1 for x in s if x["status"] == "aligned"),
        "sent_fuzzy": sum(1 for x in s if x["status"] == "fuzzy"),
        "pdf_sentences_covered": len({x["pdf"] for x in s if x["status"] == "aligned"}),
    }


def one(args):
    pair, ir_dir = args
    try:
        res = align_paper(pair["pdf_id"], ir_dir)
    except Exception:
        return {"pdf_id": pair["pdf_id"], "split": pair["split"], "error": traceback.format_exc(limit=3)}
    (OUT / "align" / f"{pair['pdf_id']}.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return {"pdf_id": pair["pdf_id"], "split": pair["split"], "drift": pair["drift"], **summarize(res)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="all", choices=["all", "dev", "val", "test"])
    ap.add_argument("--ir", default="C:/tmp/m2v3/distant/ir")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    pairs = [json.loads(l) for l in open(OUT / "pairs.jsonl", encoding="utf-8")]
    pairs = [p for p in pairs if a.split == "all" or p["split"] == a.split][: a.limit or None]
    (OUT / "align").mkdir(exist_ok=True)
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(one, [(p, a.ir) for p in pairs], chunksize=2))
    ok = [r for r in rows if "error" not in r]

    def tot(k, rs=ok):
        return sum(r[k] for r in rs)

    def agg(rs):
        rl = [v for r in rs for v in r["row_label_f1"]]
        ch = [v for r in rs for v in r["col_header_f1"]]
        exact = tot("cells_exact_unique", rs) + tot("cells_exact_struct", rs)
        return {
            "papers": len(rs),
            "pdf_tables": tot("pdf_tables", rs), "aligned": tot("pdf_tables_aligned", rs),
            "caption_only": tot("pdf_tables_caption_only", rs), "pdf_only": tot("pdf_only", rs),
            "latex_main_tables": tot("latex_main_tables", rs), "latex_main_unaligned": tot("latex_main_unaligned", rs),
            "latex_appendix_aligned": tot("latex_appendix_aligned", rs),
            "pdf_cells": tot("pdf_cells", rs), "pdf_cells_in_aligned_tables": tot("pdf_cells_in_aligned_tables", rs),
            "cells_exact": exact, "cells_exact_unique": tot("cells_exact_unique", rs),
            "cells_exact_struct": tot("cells_exact_struct", rs),
            "cells_value_differs": tot("cells_position_value_differs", rs), "cells_none": tot("cells_none", rs),
            "share_pdf_cells_exact": round(exact / max(tot("pdf_cells", rs), 1), 3),
            "row_label_f1_mean": round(st.mean(rl), 3) if rl else None,
            "row_label_f1_ge_0.8": round(sum(v >= 0.8 for v in rl) / len(rl), 3) if rl else None,
            "col_header_f1_mean": round(st.mean(ch), 3) if ch else None,
            "col_header_f1_ge_0.8": round(sum(v >= 0.8 for v in ch) / len(ch), 3) if ch else None,
            "latex_sentences": tot("latex_sentences", rs), "sent_aligned": tot("sent_aligned", rs),
            "sent_fuzzy": tot("sent_fuzzy", rs), "pdf_sentences": tot("pdf_sentences", rs),
            "pdf_sentences_covered": tot("pdf_sentences_covered", rs),
        }
    summary = {"all": agg(ok), "no_drift": agg([r for r in ok if not r["drift"]]),
               "errors": [(r["pdf_id"], r["error"][-300:]) for r in rows if "error" in r]}
    for s in ("dev", "val", "test"):
        rs = [r for r in ok if r["split"] == s]
        if rs:
            summary[s] = agg(rs)
    slim = [{k: v for k, v in r.items() if k not in ("row_label_f1", "col_header_f1")} for r in rows]
    json.dump({"summary": summary, "per_paper": slim}, open(OUT / f"align_stats_{a.split}.json", "w"), indent=1)
    print(json.dumps({k: summary[k] for k in summary if k in ("all", "no_drift", "errors")}, indent=1))


if __name__ == "__main__":
    main()
