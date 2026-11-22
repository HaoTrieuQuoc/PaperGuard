"""Phase 1 (table-first, no training): link every result-like number of the text to the table cells by value + slots.

  python phase1.py capture --split val [--mode fused] [--workers 1]   -> LatexPDF_v1/phase1/<mode>/<split>/<pid>.pkl
  python phase1.py sim --split val [--mode fused]                     -> decision study on the cached scores

`capture` runs check_paper once on the clean paper and keeps, at the TTG stage, the tables, the sentences and the
values the earlier stages (anchor, linker) already pinned. Then it scores every result-like sentence value against
every numeric cell with the TTG cross-encoder. The ranker is value-blind (the value is masked), so one pass serves the
clean paper and every simulated misprint: `sim` only changes numbers.

Nothing here reads test data. Tuning is on val (Claude-checked silver labels) and dev (distant labels).
"""
from __future__ import annotations

import argparse, contextlib, io, json, pickle, re, sys, traceback
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))
OUT = ROOT / "research" / "datasets" / "LatexPDF_v1" / "phase1"


# ---------------------------------------------------------------- capture

def capture_one(pid: str, mode: str) -> dict:
    import numpy as np
    import unified as U
    from paperguard.consistency import ttg_linker as TL, anchor, cell_facts as CFX
    from paperguard.consistency.claim_frames import sentence_values
    from paperguard.consistency.linker import in_table_area
    cap = {}
    orig = TL.ttg_claims

    def hook(tables, sents, agree, rk, covered, proposed):
        cap.update(tables=tables, sents=sents, rk=rk, covered=set(covered), proposed=list(proposed))
        return [], [], Counter()               # the pipeline's own claims are in gold/<split>/pred already
    TL.ttg_claims = hook
    try:
        U.run_mode(pid, mode, loaded=U.load(pid))
    finally:
        TL.ttg_claims = orig
    if "tables" not in cap:
        return {"pdf_id": pid, "mode": mode, "cells": {}, "mentions": [], "note": "ttg stage not reached"}
    tables, sents, rk = cap["tables"], cap["sents"], cap["rk"]
    out = {"pdf_id": pid, "mode": mode, "cells": {}, "mentions": [], "weights": dict(rk.weights),
           "k": rk.k, "max_rank": rk.max_rank, "max_margin": rk.max_margin}
    if not tables:
        return out
    try:
        facts = CFX.build_facts(tables, anchor.table_records(tables, None))
    except Exception:                                   # noqa: BLE001
        out["note"] = "no facts"
        return out
    ctext = TL.cell_texts(tables, facts, cap["proposed"], rk.dataset_names)
    src = {(t.table_id, c.row, c.col): (t, c) for t in tables for c in t.cells if c.value is not None}
    keys = [k for k in facts if k in src]
    ext = TL.column_extremes(tables)
    table_page = {t.table_id: t.page for t in tables}
    for k in keys:
        f, (t, c) = facts[k], src[k]
        out["cells"][k] = {"num": c.value, "text": c.text, "row_label": c.row_label, "col_header": list(c.col_header or []),
                           "groups": list(c.groups or []), "table_label": t.label, "page": t.page,
                           "row_path": f.row_path, "col_path": f.col_path, "model": f.model, "variant": f.variant,
                           "dataset": f.dataset, "metric": f.metric, "condition": f.condition,
                           "tokens": {a: set(b) if isinstance(b, (set, frozenset)) else b for a, b in f.tokens.items()},
                           "ext": k in ext, "ctext": ctext[k]}
    abbr = anchor.abbreviations(sents)
    prev = ""
    for j, st in enumerate(sents):
        if st.section_kind in TL.SKIP_SECTIONS:
            prev = st.text
            continue
        toks = st.text.split()
        dense = len(toks) < 6 or sum(bool(re.fullmatch(r"[\d.,%±()\-–−]+", w)) for w in toks) > 0.3 * len(toks)
        vals = sentence_values(st.text)
        rows = []
        for s, e, n in vals:
            if not (n.decimals > 0 or TL.unit_of(n) == "%"):
                continue
            if in_table_area(st, s, e, tables):
                continue
            rows.append((s, e, n))
        if rows:
            words = CFX.sentence_words(st.text, abbr)
            words_prev = CFX.sentence_words(prev, abbr) if prev else set()
            for s, e, n in rows:
                masked = TL.mask(st.text, s, e, n)
                logits = rk.scores(TL.query(masked, prev), [ctext[k] for k in keys])
                fv = TL.features(masked, prev, st.page, keys, facts, table_page, ext)
                out["mentions"].append({
                    "sent": j, "text": st.text, "prev": prev, "page": st.page, "block": st.block, "span": (s, e),
                    "num": n, "covered": (st.block, (s, e)) in cap["covered"],
                    "setting": bool(TL.SETTING_BEFORE.search(st.text[max(0, s - 40):s]) or
                                    TL.SETTING_AFTER.match(st.text[e:e + 20])),
                    "dense": dense, "bound_std": bool(n.bound or n.std),
                    "words": words, "words_prev": words_prev,
                    "logits": np.asarray(logits, dtype=np.float32),
                    "feats": np.asarray(fv, dtype=np.float32),
                    "values_in_sentence": [(a, b) for a, b, _ in vals]})
        prev = st.text
    out["keys"] = keys
    return out


def _capture(args):
    pid, mode, od = args
    f = od / f"{pid}.pkl"
    if f.exists():
        return pid, "cached"
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            r = capture_one(pid, mode)
    except Exception:                                   # noqa: BLE001
        return pid, traceback.format_exc()[-800:]
    with open(f, "wb") as fo:
        pickle.dump(r, fo)
    return pid, f"ok {len(r['mentions'])} mentions, {len(r['cells'])} cells"


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["capture", "sim"])
    ap.add_argument("--split", required=True, choices=["dev", "val"])        # never test here
    ap.add_argument("--mode", default="fused", choices=["pdf", "latex", "fused"])
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--ids", nargs="*")
    a = ap.parse_args()
    od = OUT / a.mode / a.split
    if a.cmd == "capture":
        od.mkdir(parents=True, exist_ok=True)
        ids = a.ids or json.load(open(HERE / "splits.json"))[a.split][: a.limit]
        with ProcessPoolExecutor(a.workers) as ex:
            for pid, st in ex.map(_capture, [(p, a.mode, od) for p in ids]):
                print(pid, st, flush=True)
    else:
        import phase1_sim
        phase1_sim.run(a.split, a.mode, od)


if __name__ == "__main__":
    main()
