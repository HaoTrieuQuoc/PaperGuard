"""Step 5: claim-to-cell candidates for val / test (to be labelled; no labels are made here).

  python build_gold.py --split val [--workers 4]     -> LatexPDF_v1/gold/<split>/candidates.jsonl

A *mention* is a decimal number (>= 1 decimal place, no ±) in a body sentence of the PDF, outside table / figure
regions, in a sentence aligned (or fuzzy-aligned) to a LaTeX sentence that prints the same number. The same rule
holds for every experiment, so E1 / E2 / E3 are scored on the same mentions.

Candidates of a mention are the PDF table cells that print the same number (value and decimals equal). Each gets
its LaTeX twin when the alignment matched it exactly, and the LaTeX row label / column header (cleaner to read).
A mention with no candidate cell is NONE by construction (no cell prints it); one with candidates needs a label:
the cell the sentence reports, or NONE (the number is a setting, a difference, another experiment ...).
"""
from __future__ import annotations

import argparse, contextlib, io, json, re, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))
OUT = ROOT / "research" / "datasets" / "LatexPDF_v1"
SKIP_SECTIONS = ("related_work", "references", "back")
NUM_TOKEN = r"(?<![\d.]){}(?![\d])"
# a section / figure / table / equation number ("Sec. 3.2", "Sec. 4.2 and 4.3"): not a fact, left out
REF_CTX = re.compile(r"\b(?:Sec|Secs|Section|Sections|Fig|Figs|Figure|Tab|Table|Eq|Equation|Appendix|Alg|Algorithm)"
                     r"\.?\s*\(?\d+(?:\.\d+)*\)?(?:\s*(?:,|and|or|to|-|–)\s*(?:Sec\.?\s*)?\(?\d+(?:\.\d+)*\)?)*$")


def mentions(pid: str) -> tuple[list[dict], Counter]:
    import unified as U
    from paperguard.consistency.document import words_from_pdf, attach_labels, sentences
    from paperguard.consistency.tables import build_tables
    from paperguard.consistency.numbers import find_numbers
    paper, doc, al, pdf = U.load(pid)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        words = words_from_pdf(pdf)
        sents = sentences(paper, attach_labels(paper, words))
        tables = build_tables(paper, words, pdf)
    s_map = {}
    for x in al["sentences"]:
        if x["status"] in ("aligned", "fuzzy") and (x["pdf"] not in s_map or x["ratio"] > s_map[x["pdf"]][1]):
            s_map[x["pdf"]] = (x["latex"], x["ratio"])
    c_map = {(m["pdf"]["table"], m["pdf"]["row"], m["pdf"]["col"]): m["latex"] for m in al["cells"]
             if m["match"] in ("exact_unique", "exact_struct")}
    cells = [(t, c) for t in tables for c in t.cells if c.value is not None]
    from paperguard.consistency.tables import _is_number_cell
    twins = {(m["latex"]["table_id"], m["latex"]["row"], m["latex"]["col"], m["latex"].get("part", -1))
             for m in al["cells"] if m["match"] in ("exact_unique", "exact_struct")}
    lt_only = []
    for t in doc["tables"]:
        if t["in_appendix"]:
            continue
        for c in t["cells"]:
            v = _is_number_cell(c["text"])
            key = (t["table_id"], c["row"], c["col"], c.get("part", -1))
            if v is not None and key not in twins:
                lt_only.append((t, c, v, key))
    st = Counter()
    out = []
    for j, s in enumerate(sents):
        if s.section_kind in SKIP_SECTIONS:
            continue
        occ = Counter()
        for a, b, n in find_numbers(s.text):
            vt = s.text[a:b].strip()
            m_core = re.search(r"\d*\.\d+", vt)
            if n.decimals < 1 or "±" in vt or not m_core:
                continue
            core = m_core.group(0)
            k = occ[core]
            occ[core] += 1
            if REF_CTX.search(s.text[:b].rstrip(" )")) and not re.search(r"%", vt):
                st["drop_reference"] += 1
                continue
            ws = [w for x0, x1, w in s.spans if x0 < b and x1 > a]
            if ws:
                w = ws[0]
                cx, cy = (w.bbox[0] + w.bbox[2]) / 2, (w.bbox[1] + w.bbox[3]) / 2
                if any(t.page == w.page and t.bbox[0] - 2 <= cx <= t.bbox[2] + 2 and t.bbox[1] - 2 <= cy <= t.bbox[3] + 2
                       for t in tables) or w.label in ("table", "figure", "caption", "equation"):
                    st["drop_in_table_or_figure"] += 1
                    continue
            st["mentions_pdf"] += 1
            if j not in s_map:
                st["drop_sentence_not_aligned"] += 1
                continue
            li = s_map[j][0]
            pat = NUM_TOKEN.format(re.escape(core))
            if len(re.findall(pat, doc["sentences"][li]["text"])) <= k:
                st["drop_value_not_in_latex_sentence"] += 1
                continue
            cand = []
            for t, c in cells:
                if abs(c.value.value - n.value) < 1e-12 and c.value.decimals == n.decimals:
                    lt = c_map.get((t.table_id, c.row, c.col))
                    cand.append({"pdf": [t.table_id, c.row, c.col], "table": t.label, "page": t.page,
                                 "caption": (t.caption or "")[:160], "text": c.text,
                                 "row_label": (lt or {}).get("row_label") or c.row_label,
                                 "col_header": " / ".join((lt or {}).get("col_header") or c.col_header or []),
                                 "pdf_row_label": c.row_label, "pdf_col_header": " / ".join(c.col_header or []),
                                 "latex": [lt["table_id"], lt["row"], lt["col"], lt.get("part", -1)] if lt else None})
            for t, c, v, key in lt_only:
                if v.value is not None and abs(v.value - n.value) < 1e-12 and v.decimals == n.decimals:
                    cand.append({"pdf": None, "id": ["latex", *key], "table": f"Table {t['number']} (LaTeX only)",
                                 "page": None, "caption": (t.get("caption") or "")[:160], "text": c["text"],
                                 "row_label": c.get("row_label") or "", "col_header": " / ".join(c.get("col_header") or []),
                                 "pdf_row_label": None, "pdf_col_header": None, "latex": list(key)})
            for c in cand:
                c.setdefault("id", c["pdf"])
            st["mentions"] += 1
            st["with_candidates" if cand else "no_candidate"] += 1
            out.append({"pdf_id": pid, "mid": f"{pid}#{j}#{core}#{k}", "pdf_sentence": j, "latex_sentence": li,
                        "value": core, "occurrence": k, "section": s.section_kind, "page": s.page,
                        "sentence": s.text, "prev": sents[j - 1].text if j else "",
                        "span": [a, b], "candidates": cand})
    return out, st


def one(pid):
    try:
        return pid, *mentions(pid), None
    except Exception as e:                       # noqa: BLE001
        return pid, [], Counter(), repr(e)[:300]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    ids = json.load(open(HERE / "splits.json"))[a.split]
    od = OUT / "gold" / a.split
    od.mkdir(parents=True, exist_ok=True)
    tot = Counter()
    rows = []
    with ProcessPoolExecutor(a.workers) as ex:
        for pid, ms, st, err in ex.map(one, ids):
            if err:
                print("ERROR", pid, err)
            tot += st
            rows += ms
            print(pid, dict(st), flush=True)
    with open(od / "candidates.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (od / "candidate_stats.json").write_text(json.dumps(dict(tot), indent=1), encoding="utf-8")
    print(dict(tot))


if __name__ == "__main__":
    main()
