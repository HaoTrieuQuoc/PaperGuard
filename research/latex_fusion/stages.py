"""Stage-by-stage benchmark of the LaTeX-first consistency pipeline on val (Claude-checked silver labels).

  python stages.py dump  [--workers 2]   -> LatexPDF_v1/stages/val/<pid>.pkl
  python stages.py report                -> results/stages_val.json

LaTeX-first = check_paper on the LaTeX parse (run_mode "latex"): table values and structure from the LaTeX tables,
the text from the LaTeX sentences (same version as the tables), value-first linking (ttg_linker.VALUE_FIRST).
Values of the text that no table holds go to the text<->text checks.

For every gold mention of val (gold/val/labels.jsonl, fact R/O, cells):
  S1 table     the gold cell is a cell of the LaTeX tables and holds the sentence's value
  S2 mention   the value is read as a mention (decimal or %, body section, LaTeX sentence found)
  S3 slots     which fields of the gold cell the sentence or the previous one names (model, dataset, metric,
               condition, variant); how many cells hold the same value (ambiguity)
  S4 link      the pipeline links the mention to the gold cell (pred files: gold/val/pred*/)
  S5 decision  injected misprints caught / false flags on clean papers (results/val_<mode>_<variant>/)
Plus the table stage itself: LaTeX numeric cells vs the PDF table parser (alignment), and the text-only results.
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
LP = ROOT / "research" / "datasets" / "LatexPDF_v1"
DUMP = LP / "stages" / "val"
NUM_TOKEN = r"(?<![\d.]){}(?![\d])"


def dump_one(pid: str) -> dict:
    import unified as U
    from paperguard.consistency import ttg_linker as TL, anchor, cell_facts as CFX
    from paperguard.consistency.claim_frames import sentence_values
    cap = {}
    orig = TL.ttg_claims

    def hook(tables, sents, agree, rk, covered, proposed):
        cap.update(tables=tables, sents=sents, covered=set(covered))
        return [], [], Counter()
    TL.ttg_claims = hook
    loaded = U.load(pid)
    paper, doc, al, pdf = loaded
    try:
        U.run_mode(pid, "latex", loaded=loaded)
    finally:
        TL.ttg_claims = orig
    tables, sents = cap.get("tables") or [], cap.get("sents") or []
    out = {"pdf_id": pid, "cells": {}, "sents": [], "doc2pos": {}, "covered": sorted(cap.get("covered") or []),
           "table_stage": {}}
    pos = 0
    for k, s in enumerate(doc["sentences"]):
        if not s["in_appendix"]:
            out["doc2pos"][k] = pos
            pos += 1
    facts = {}
    if tables:
        try:
            facts = CFX.build_facts(tables, anchor.table_records(tables, None))
        except Exception:                                    # noqa: BLE001
            facts = {}
    for t in tables:
        for c in t.cells:
            if c.value is None:
                continue
            k = (t.table_id, c.row, c.col)
            f = facts.get(k)
            p = c.prov["latex"]
            out["cells"][k] = {"num": c.value, "text": c.text, "table_label": t.label, "row_label": c.row_label,
                               "col_header": list(c.col_header or []), "groups": list(c.groups or []),
                               "latex": (p["table_id"], p["row"], p["col"], p["part"]),
                               "model": f.model if f else None, "dataset": f.dataset if f else None,
                               "metric": f.metric if f else None, "condition": f.condition if f else None,
                               "variant": f.variant if f else None,
                               "tokens": ({a: (set(b) if isinstance(b, (set, frozenset)) else b) for a, b in f.tokens.items()}
                                          if f else {})}
    abbr = anchor.abbreviations(sents) if sents else {}
    prev = ""
    for j, st in enumerate(sents):
        vals = [(s, e, n) for s, e, n in sentence_values(st.text)]
        out["sents"].append({"text": st.text, "section": st.section_kind, "block": st.block,
                             "words": CFX.sentence_words(st.text, abbr),
                             "words_prev": CFX.sentence_words(prev, abbr) if prev else set(),
                             "values": [(s, e, n) for s, e, n in vals]})
        prev = st.text
    # table stage: LaTeX main-body numeric cells vs the PDF table parser (alignment.json)
    ts = Counter()
    for m in al["cells"]:
        ts["latex_cells_aligned_" + m["match"]] += 1
    out["table_stage"] = dict(ts)
    out["table_stage"]["latex_numeric_cells"] = len(out["cells"])
    out["table_stage"]["latex_cells_with_row_label"] = sum(bool((c["row_label"] or "").strip()) for c in out["cells"].values())
    out["table_stage"]["latex_cells_with_col_header"] = sum(any((h or "").strip() for h in c["col_header"]) for c in out["cells"].values())
    return out


def _dump(args):
    pid, od = args
    f = od / f"{pid}.pkl"
    if f.exists():
        return pid, "cached"
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            r = dump_one(pid)
    except Exception:                                        # noqa: BLE001
        return pid, traceback.format_exc()[-800:]
    pickle.dump(r, open(f, "wb"))
    return pid, f"ok {len(r['sents'])} sentences, {len(r['cells'])} cells"


def _span(text, core, occ):
    ms = list(re.finditer(NUM_TOKEN.format(re.escape(core)), text))
    return ms[occ].span() if 0 <= occ < len(ms) else None


def report():
    from paperguard.consistency import ttg_linker as TL
    from paperguard.consistency.anchor import num_agree, _tokens
    from paperguard.consistency.numbers import parse_number
    gd = LP / "gold" / "val"
    labels = {json.loads(l)["mid"]: json.loads(l) for l in open(gd / "labels.jsonl", encoding="utf-8")}
    cands = [json.loads(l) for l in open(gd / "candidates.jsonl", encoding="utf-8")]
    preds = {}
    for tag, mode in (("", "pdf"), ("", "fused"), ("", "latex"), ("_vf_cite", "fused"), ("_vf_latex", "latex")):
        name = f"{mode}{tag or '_base'}"
        preds[name] = {}
        for f in (gd / f"pred{tag}").glob("*.json"):
            rows = json.load(open(f, encoding="utf-8"))["modes"].get(mode)
            if rows is not None:
                preds[name][f.stem] = rows
    import unified as U
    dumps = {f.stem: pickle.load(open(f, "rb")) for f in DUMP.glob("*.pkl")}
    recs = []
    table_stage = Counter()
    for pid, d in dumps.items():
        for k, v in d["table_stage"].items():
            table_stage[k] += v
    p2l_all = {}
    for pid in dumps:
        _, doc, al, _ = U.load(pid)
        p2l = {(m["pdf"]["table"], m["pdf"]["row"], m["pdf"]["col"]):
               (m["latex"]["table_id"], m["latex"]["row"], m["latex"]["col"], m["latex"].get("part", -1))
               for m in al["cells"] if m["match"] in ("exact_unique", "exact_struct")}
        p2l_all[pid] = p2l
    for c in cands:
        pid = c["pdf_id"]
        d = dumps.get(pid)
        lab = labels[c["mid"]]
        r = {"pid": pid, "mid": c["mid"], "value": c["value"], "fact": lab["fact"], "sentence": c["sentence"][:300],
             "gold": "linked" if lab["cells"] else "none",
             "gold_latex_only": bool(lab["cells"]) and all(x[0] == "latex" for x in lab["cells"])}
        # S4 links of every pipeline variant (pdf space ids, as score_gold)
        gold = {tuple(x) for x in lab["cells"]}
        for name, pp in preds.items():
            rows = [x for x in pp.get(pid, []) if x["pdf_sentence"] == c["pdf_sentence"] and x["value"] == c["value"]
                    and x["occurrence"] == c["occurrence"]]
            cell = next((tuple(x["cell"]) for x in rows if x["cell"]), None)
            r[f"link_{name}"] = "correct" if (gold and cell in gold) else "wrong_cell" if (gold and cell) else \
                "missed" if gold else ("false_link" if cell else "ok_none")
            r[f"result_{name}"] = any(not x["setting"] and x["model"] and x["metric"] for x in rows)
        if d is None:
            r["stage"] = "no_dump"
            recs.append(r)
            continue
        pos = d["doc2pos"].get(c["latex_sentence"])
        st = d["sents"][pos] if pos is not None and pos < len(d["sents"]) else None
        sp = _span(st["text"], c["value"], c["occurrence"]) if st else None
        n = None
        if sp:
            n = next((v for s, e, v in st["values"] if s <= sp[0] < e), None)
        # S2 mention
        r["s2_sentence_found"] = st is not None
        r["s2_value_found"] = n is not None
        r["s2_mention"] = bool(n is not None and st["section"] not in TL.SKIP_SECTIONS and
                               (n.decimals > 0 or TL.unit_of(n) == "%"))
        # S1 table: the gold cell in the LaTeX tables
        gkeys = []
        lt = {v["latex"]: k for k, v in d["cells"].items()}
        for x in gold:
            lk = tuple(x[1:]) if x[0] == "latex" else p2l_all[pid].get(tuple(x))
            if lk and tuple(lk) in lt:
                gkeys.append(lt[tuple(lk)])
        r["s1_gold_cell_in_latex"] = bool(gkeys) if gold else None
        r["s1_value_agrees"] = (any(num_agree(n, d["cells"][k]["num"]) for k in gkeys) if (gkeys and n is not None)
                                else None)
        # S3 slots of the gold cell
        if gkeys and st is not None:
            W = st["words"] | st["words_prev"]
            best = None
            for k in gkeys:
                cc, tk = d["cells"][k], d["cells"][k]["tokens"]
                named = {"model": bool(_tokens(tk.get("base") or "")) and _tokens(tk.get("base") or "") <= W}
                for fld in ("dataset", "metric", "condition", "variant"):
                    t = tk.get(fld) or set()
                    named[fld] = bool(t) and t <= W
                has = {f: bool(cc[f]) if f != "model" else bool(tk.get("base")) for f in named}
                if best is None or sum(named.values()) > sum(best[0].values()):
                    best = (named, has)
            r["s3_named"], r["s3_cell_has"] = best
            r["s3_n_named"] = sum(best[0].values())
        if n is not None:
            r["s3_cells_same_value"] = sum(num_agree(n, v["num"]) for v in d["cells"].values())
            others = sum(1 for s2 in d["sents"] for s, e, v in s2["values"] if s2 is not st and num_agree(n, v)
                         and v.decimals == n.decimals)
            r["text_repeats"] = others
        recs.append(r)
    out = {"n_papers": len(dumps), "table_stage": dict(table_stage), "mentions": recs}
    # injected misprints and clean findings per variant
    import eval_consistency as E
    inj = {}
    for name in ("val_pdf_base", "val_fused_base", "val_fused_vf_cite", "val_latex_base", "val_latex_vf"):
        dd = HERE / "results" / name / "runs"
        if not dd.exists():
            continue
        cnt, rows = Counter(), []
        for f in sorted(dd.glob("*.json")):
            x = json.load(open(f, encoding="utf-8"))
            if "error" in x:
                cnt["error"] += 1
                continue
            mode = next(iter(x["modes"]))
            m = x["modes"][mode]
            cnt["clean_findings"] += len(m["clean"])
            for sd, fs in zip(x["sites"], m["injected"]):
                o = E.outcome(sd, fs)
                cnt[o] += 1
                cnt[f"{sd['kind']}:{o}"] += 1
                rows.append({"pid": x["pdf_id"], "kind": sd["kind"], "value": sd["value"], "new": sd["new"], "outcome": o})
            for fnd in m["clean"]:
                rows.append({"pid": x["pdf_id"], "kind": "clean_finding", "title": fnd["title"][:160]})
        inj[name] = {"counts": dict(cnt), "rows": rows}
    out["injection"] = inj
    (HERE / "results" / "stages_val.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str),
                                                    encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["dump", "report"])
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--split", default="val", choices=["dev", "val"])        # never test
    a = ap.parse_args()
    if a.cmd == "dump":
        od = DUMP.parent / a.split
        od.mkdir(parents=True, exist_ok=True)
        ids = json.load(open(HERE / "splits.json"))[a.split]
        with ProcessPoolExecutor(a.workers) as ex:
            for pid, st in ex.map(_dump, [(p, od) for p in ids]):
                print(pid, st, flush=True)
    else:
        o = report()
        print(o["n_papers"], "papers", len(o["mentions"]), "mentions")


if __name__ == "__main__":
    main()
