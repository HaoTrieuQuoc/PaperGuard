"""TTG dataset v1: distant-supervised (number in a sentence) <-> (table cell) links, value-blind.

For every paper (PaperIR json + PDF):
  * cells.jsonl     every numeric table cell as a masked Cell Fact ("Table 1 | row: Ours | column: CUB › H | ...")
  * mentions.jsonl  every result-like number of the body text, masked as [NUM], with its label:
        cell_id   the number equals exactly ONE cell of the paper (`tier` strong: the row or column is also named
                  around it; weak: the value alone)
        AMBIG     it equals several cells (kept with the candidates; not a training positive)
        NONE      it equals no cell and is not near any (no misprint-like cell)
        NEAR      no equal cell, but a misprint-like one (excluded from training: could be an error)
Splits are by document (sha1(pid, seed 7)); the Test_Matcher v2 papers are put in `excluded_v2` so they never
train the model. No LLM, no hand label. Values are masked so the model links by context only.

  python build_pairs.py <ir_dir> <pdf_dir> <out_dir> [--workers 6] [--limit N]
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import re
import sys
import traceback
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "platform" / "backend" / "src"
sys.path.insert(0, str(BACKEND))

V2_GT = Path(__file__).resolve().parents[1] / "datasets" / "Test_Matcher_v2" / "gt.jsonl"
SKIP_SECTIONS = {"related_work", "references", "back"}


def split_of(pid: str, v2: set) -> str:
    if pid in v2:
        return "excluded_v2"
    h = int(hashlib.sha1(f"{pid}:7".encode()).hexdigest(), 16) % 100
    return "train" if h < 80 else "dev" if h < 90 else "test"


SETTING_BEFORE = re.compile(r"(?:momentum|learning\s+rate|lr|weight\s+decay|decay|dropout|batch\s+size|temperature|"
                            r"threshold|margin|beta\d?|alpha|lambda|epsilon|warm-?up|ratio\s+of|set\s+(?:to|as)|"
                            r"=|Sect\.?|Section|Fig\.?|Figure|Eq\.?|Equation|Algorithm|line|Appendix)\s*(?:of|is|to|as)?\s*$", re.I)
SETTING_AFTER = re.compile(r"\s*(?:epochs?|iterations?|steps?|layers?|heads?|GB|MB|K|M|images|samples|"
                           r"classes|frames|pixels|px|ms|seconds?|hours?|GPUs?|TOPS)", re.I)


def _unit_ok(a, b) -> bool:
    """× / x factors only match × cells; % is handled by num_agree."""
    fa = (a.unit or "") in ("x", "×")
    fb = (b.unit or "") in ("x", "×")
    return fa == fb


def unit_of(n) -> str:
    return "%" if "%" in (n.unit or "") else ""


def mask(text: str, s: int, e: int, n) -> str:
    return text[:s] + "[NUM]" + unit_of(n) + text[e:]


def serialize(f, caption: str, proposed: list) -> str:
    row = " › ".join(p for p in f.row_path if p)
    ours = ""
    from paperguard.consistency.vocab import OURS_LABEL_RE
    if proposed and OURS_LABEL_RE.search(row):
        ours = f" (proposed method: {proposed[0]})"
    bits = [f"{f.table_label}", f"row: {row}{ours}", f"column: {' › '.join(f.col_path) or '-'}"]
    for k in ("model", "variant", "dataset", "metric", "condition"):
        v = getattr(f, k)
        if v:
            bits.append(f"{k}: {v}")
    bits.append(f"caption: {caption[:160]}")
    return " | ".join(bits)


def process(pid: str, ir_dir: str, pdf_dir: str, split: str) -> dict:
    from paperguard.consistency import anchor, extract
    from paperguard.consistency.cell_facts import build_facts
    from paperguard.consistency.claim_frames import sentence_values
    from paperguard.consistency.checker import near_miss
    from paperguard.consistency.document import attach_labels, sentences, words_from_pdf
    from paperguard.consistency.tables import build_tables
    from paperguard.consistency.vocab import OURS_LABEL_RE
    ir = json.load(open(Path(ir_dir) / f"{pid}.json", encoding="utf-8"))
    pdf = str(Path(pdf_dir) / f"{pid}.pdf")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        words = words_from_pdf(pdf)
        sents = sentences(ir, attach_labels(ir, words))
        vocab = extract.PaperVocab()
        extract.learn_proposed(vocab, " ".join(s.text for s in sents if s.section_kind in ("abstract", "introduction", "front")))
        tables = build_tables(ir, words, pdf)
        facts = build_facts(tables, anchor.table_records(tables, None))
    caps = {t.table_id: t.caption for t in tables}
    cells_by_id = {}
    cells_out = []
    for (tid, r, c), f in facts.items():
        cell = next((x for t in tables if t.table_id == tid for x in t.cells if x.row == r and x.col == c), None)
        if cell is None or cell.value is None:
            continue
        cells_by_id[f.cell_id] = (f, cell)
        cells_out.append({"pid": pid, "split": split, "cell_id": f"{pid}#{f.cell_id}", "table_id": tid, "table_label": f.table_label,
                          "row": r, "col": c, "value_text": f.value_text, "unit": unit_of(cell.value),
                          "decimals": cell.value.decimals, "row_path": f.row_path, "col_path": f.col_path,
                          "text": serialize(f, caps.get(tid, ""), vocab.proposed)})
    ments = []
    stats = Counter()
    prev = ""
    for i, st in enumerate(sents):
        if st.section_kind in SKIP_SECTIONS:
            prev = st.text
            continue
        toks = st.text.split()
        if len(toks) < 6 or sum(bool(re.fullmatch(r"[\d.,%±()\-–−]+", w)) for w in toks) > 0.3 * len(toks):
            stats["SKIP_numeric_line"] += 1                 # table / algorithm text that leaked into the body
            prev = st.text
            continue
        vals = sentence_values(st.text)
        tabs_named = {m.group(1) for m in re.finditer(r"(?:Table|Tab\.)\s*(\d+)", st.text)}
        for k, (s, e, n) in enumerate(vals):
            if SETTING_BEFORE.search(st.text[max(0, s - 40):s]) or SETTING_AFTER.match(st.text[e:e + 20]):
                stats["SETTING"] += 1                      # a hyper-parameter / count, not a result
                continue
            eq = [cid for cid, (f, cell) in cells_by_id.items() if anchor.num_agree(n, cell.value)
                  and (cell.value.decimals > 0) == (n.decimals > 0) and _unit_ok(n, cell.value)]
            near = [] if eq else [cid for cid, (f, cell) in cells_by_id.items()
                                  if near_miss(n, cell.value, 1, 1) and n.decimals == cell.value.decimals]
            ctx = anchor._tokens(prev + " " + st.text)
            tier = None
            result_like = n.decimals > 0 or unit_of(n) == "%"

            def hits(cid):
                f, _ = cells_by_id[cid]
                row_t = anchor._tokens(f.row_path[-1]) if f.row_path else set()
                col_t = anchor._tokens(" ".join(f.col_path))
                ours = bool(OURS_LABEL_RE.search(" ".join(f.row_path))) and bool(re.search(
                    r"(?:our|ours|we|proposed)", prev + " " + st.text, re.I))
                return (bool(row_t and row_t & ctx) or ours,
                        bool(col_t and col_t & ctx) or f.table_label.split()[-1] in tabs_named)
            if eq and not result_like:
                label = "INT_UNIQUE" if len(eq) == 1 else "AMBIG"   # integers coincide too often to be positives
            elif len(eq) == 1:
                label = eq[0]
                rh, ch = hits(label)
                tier = "strong" if rh and ch else "medium" if rh or ch else "weak"
            elif len(eq) > 1:
                both = [c for c in eq if all(hits(c))]
                if len(both) == 1:                          # several equal cells, one named by row AND column
                    label, tier = both[0], "strong_disamb"
                else:
                    label = "AMBIG"
            elif near:
                label = "NEAR"
            else:
                label = "NONE"
            stats[label if tier is None else f"cell_{tier}"] += 1
            ments.append({"pid": pid, "split": split, "mention_id": f"{pid}:s{i}:v{k}", "section": st.section_kind,
                          "section_title": st.section_title, "page": st.page,
                          "text": mask(st.text, s, e, n), "prev": prev, "value_text": st.text[s:e],
                          "unit": unit_of(n), "decimals": n.decimals, "n_values_in_sentence": len(vals),
                          "value_index": k, "label": (f"{pid}#{label}" if tier else label), "tier": tier,
                          "candidates": [f"{pid}#{c}" for c in (eq if label in ("AMBIG", "INT_UNIQUE") else near if label == "NEAR" else [])]})
        prev = st.text
    stats["cells"] = len(cells_out)
    stats["tables"] = len(tables)
    return {"pid": pid, "cells": cells_out, "mentions": ments, "stats": dict(stats)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ir_dir")
    ap.add_argument("pdf_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    v2 = {json.loads(l)["paper_id"] for l in open(V2_GT, encoding="utf-8")}
    pids = sorted(p.stem for p in Path(a.ir_dir).glob("*.json") if (Path(a.pdf_dir) / f"{p.stem}.pdf").exists())
    if a.limit:
        pids = pids[:a.limit]
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    tot, by_split, fails = Counter(), Counter(), []
    with open(out / "cells.jsonl", "w", encoding="utf-8") as fc, open(out / "mentions.jsonl", "w", encoding="utf-8") as fm, \
            ProcessPoolExecutor(a.workers) as ex:
        futs = {ex.submit(process, p, a.ir_dir, a.pdf_dir, split_of(p, v2)): p for p in pids}
        for k, fu in enumerate(as_completed(futs), 1):
            p = futs[fu]
            try:
                r = fu.result()
            except Exception:
                fails.append((p, traceback.format_exc().splitlines()[-1]))
                continue
            for c in r["cells"]:
                fc.write(json.dumps(c, ensure_ascii=False) + "\n")
            for m in r["mentions"]:
                fm.write(json.dumps(m, ensure_ascii=False) + "\n")
            tot.update(r["stats"])
            sp = split_of(p, v2)
            by_split[sp] += 1
            for m in r["mentions"]:
                if m["tier"] in ("strong", "strong_disamb"):
                    by_split[f"{sp}:pos"] += 1
            if k % 50 == 0:
                print(f"{k}/{len(pids)}", flush=True)
    summary = {"papers": len(pids), "failed": len(fails), "totals": dict(tot), "by_split": dict(by_split),
               "failures": fails[:30]}
    json.dump(summary, open(out / "summary.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in summary.items() if k != "failures"}, indent=1))


if __name__ == "__main__":
    main()
