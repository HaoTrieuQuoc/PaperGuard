"""Phase 2 data: TTG_latex_v1, (sentence, cell) pairs for the TTG cell ranker from the PDF+LaTeX pairs.

  python phase2_data.py dump  --split dev|val [--workers 2]   -> LatexPDF_v1/phase2/dump/<split>/<pid>.pkl
  python phase2_data.py build                                 -> research/datasets/TTG_latex_v1/*.jsonl

`dump` runs check_paper (fused: PDF sentences, PDF tables with the LaTeX row labels / headers / groups) up to the TTG
stage and keeps every numeric cell in the ranker's own text format (ttg_linker.cell_texts, as at inference), every
decimal / % value of the prose with its masked sentence, and the value-first masks and slot scores
(platform value_first.py).

`build` labels the dev mentions (no LLM, no hand labels; distant):
  unique   the value is in exactly one cell     -> strong (>= 2 fields of the cell named), medium (1), weak (0;
                                                   kept only for values of >= 3 digits, weight 0.5)
  ambig    several cells hold it; exactly one names the most fields (>= 1) -> strong_disamb
  near     no cell holds it but a typo-compatible one does -> left out (a possible misprint: never trained on)
  none     no cell holds it, none is typo-compatible       -> NONE (weight 0.5)
A value said as a gain only matches signed cells (value_first.is_gain). The cells use the LaTeX structure through the
fusion, which is what makes the slot names clean.
Splits: dev papers train, except a holdout of 10 of the 38 dev papers with distant labels (seed 2026). Val gives the
selection file from its Claude-checked labels (labels.jsonl: cells / NONE). Test is never read.
"""
from __future__ import annotations

import argparse, contextlib, io, json, pickle, random, re, sys, traceback
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))
LP = ROOT / "research" / "datasets" / "LatexPDF_v1"
DUMP = LP / "phase2" / "dump"
OUT = ROOT / "research" / "datasets" / "TTG_latex_v1"


def dump_one(pid: str) -> dict:
    import unified as U
    from paperguard.consistency import ttg_linker as TL, anchor, cell_facts as CFX, value_first as VF
    from paperguard.consistency.claim_frames import sentence_values
    from paperguard.consistency.linker import in_table_area
    cap = {}
    orig = TL.ttg_claims

    def hook(tables, sents, agree, rk, covered, proposed):
        cap.update(tables=tables, sents=sents, rk=rk, covered=set(covered), proposed=list(proposed))
        return [], [], Counter()
    TL.ttg_claims = hook
    try:
        U.run_mode(pid, "fused", loaded=U.load(pid))
    finally:
        TL.ttg_claims = orig
    out = {"pdf_id": pid, "cells": [], "mentions": []}
    if not cap.get("tables"):
        return out
    tables, sents, rk = cap["tables"], cap["sents"], cap["rk"]
    facts = CFX.build_facts(tables, anchor.table_records(tables, None))
    ctext = TL.cell_texts(tables, facts, cap["proposed"], rk.dataset_names)
    src = {(t.table_id, c.row, c.col): (t, c) for t in tables for c in t.cells if c.value is not None}
    keys = [k for k in facts if k in src]
    if not keys:
        return out
    vc = VF.Cells(keys, facts, src)
    for k in keys:
        t, c = src[k]
        f = facts[k]
        out["cells"].append({"key": list(k), "table_label": t.label, "value_text": c.text, "unit": c.value.unit or "",
                             "decimals": c.value.decimals, "row_path": f.row_path, "col_path": f.col_path,
                             "text": ctext[k]})
    abbr = anchor.abbreviations(sents)
    prev = ""
    for j, st in enumerate(sents):
        if st.section_kind in TL.SKIP_SECTIONS:
            prev = st.text
            continue
        for s, e, n in sentence_values(st.text):
            if not (n.decimals > 0 or TL.unit_of(n) == "%") or n.bound or n.std or in_table_area(st, s, e, tables):
                continue
            words = CFX.sentence_words(st.text, abbr) | (CFX.sentence_words(prev, abbr) if prev else set())
            slot, nslot = vc.slots(words, st.text, prev)
            ag, ty = vc.masks(n, VF.is_gain(st.text, s, e), anchor.num_agree)
            out["mentions"].append({"sent": j, "span": [s, e], "value_text": st.text[s:e], "unit": n.unit or "",
                                    "decimals": n.decimals, "digits": len(re.sub(r"\D", "", n.text.split("±")[0])),
                                    "text": TL.mask(st.text, s, e, n), "raw": st.text, "prev": prev[-300:],
                                    "section": st.section_kind,
                                    "agree": [i for i, x in enumerate(ag) if x], "typo": [i for i, x in enumerate(ty) if x],
                                    "nslot": nslot})
        prev = st.text
    return out


def _dump(args):
    pid, od = args
    f = od / f"{pid}.pkl"
    if f.exists():
        return pid, "cached"
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            r = dump_one(pid)
    except Exception:                                     # noqa: BLE001
        return pid, traceback.format_exc()[-800:]
    pickle.dump(r, open(f, "wb"))
    return pid, f"ok {len(r['mentions'])} mentions, {len(r['cells'])} cells"


def _occ(text, core, start):
    k = 0
    for m in re.finditer(r"(?<![\d.]){}(?![\d])".format(re.escape(core)), text):
        if m.end() > start:
            return k
        k += 1
    return -1


def build():
    splits = json.load(open(HERE / "splits.json"))
    assert not set(splits["test"]) & set(splits["dev"]) and not set(splits["test"]) & set(splits["val"])
    distant = json.load(open(HERE / "results" / "phase1_dev_ids.json"))        # the 38 dev papers with distant labels
    rng = random.Random(2026)
    hold = sorted(rng.sample(sorted(distant), 10))
    OUT.mkdir(parents=True, exist_ok=True)
    cells_out, rows = [], {"train": [], "holdout": [], "select": []}
    stats = Counter()
    for split in ("dev", "val"):
        gold = {}
        if split == "val":
            gd = LP / "gold" / "val"
            lab = {json.loads(l)["mid"]: json.loads(l) for l in open(gd / "labels.jsonl", encoding="utf-8")}
            for l in open(gd / "candidates.jsonl", encoding="utf-8"):
                c = json.loads(l)
                gold[(c["pdf_id"], c["pdf_sentence"], c["value"], c["occurrence"])] = lab[c["mid"]]
        for f in sorted((DUMP / split).glob("*.pkl")):
            d = pickle.load(open(f, "rb"))
            pid = d["pdf_id"]
            tag = "latex:" + pid
            cid = [f"{tag}#{c['key'][0]}:r{c['key'][1]}c{c['key'][2]}" for c in d["cells"]]
            for c, i in zip(d["cells"], cid):
                cells_out.append({"pid": tag, "split": split, "cell_id": i, "table_id": c["key"][0],
                                  "table_label": c["table_label"], "row": c["key"][1], "col": c["key"][2],
                                  "value_text": c["value_text"], "unit": c["unit"], "decimals": c["decimals"],
                                  "row_path": c["row_path"], "col_path": c["col_path"], "text": c["text"]})
            for mi, m in enumerate(d["mentions"]):
                base = {"pid": tag, "mention_id": f"{tag}:{m['sent']}:{m['span'][0]}", "style": "natural",
                        "section": m["section"], "text": m["text"], "prev": m["prev"], "value_text": m["value_text"],
                        "unit": m["unit"], "decimals": m["decimals"], "group": "latex", "candidates": [],
                        "value_elsewhere": False}
                if split == "val":
                    mc = re.search(r"\d*\.\d+", m["value_text"])
                    if not mc:
                        continue
                    g = gold.get((pid, m["sent"], mc.group(0), _occ(m["raw"], mc.group(0), m["span"][0])))
                    if g is None:
                        continue
                    if g["cells"]:
                        ok = [cid[i] for i, c in enumerate(d["cells"]) if c["key"] in [list(x) for x in g["cells"]]]
                        if not ok:
                            stats["val_gold_cell_not_in_fused"] += 1
                            continue
                        rows["select"].append({**base, "split": "val", "label": ok[0], "tier": "gold_val", "weight": 1.0})
                        stats["val_linked"] += 1
                    else:
                        rows["select"].append({**base, "split": "val", "label": "NONE", "tier": "gold_val_none", "weight": 1.0})
                        stats["val_none"] += 1
                    continue
                part = "holdout" if pid in hold else "train"
                ag, ty, ns = m["agree"], m["typo"], m["nslot"]
                if len(ag) == 1:
                    i = ag[0]
                    tier = "strong" if ns[i] >= 2 else "medium" if ns[i] == 1 else "weak"
                    if tier == "weak" and m["digits"] < 3:
                        stats["skip_weak_short"] += 1
                        continue
                    w = 0.5 if tier == "weak" else 1.0
                    label = cid[i]
                elif len(ag) > 1:
                    best = max(ns[i] for i in ag)
                    top = [i for i in ag if ns[i] == best]
                    if best < 1 or len(top) > 1:
                        stats["skip_ambig"] += 1
                        continue
                    tier, w, label = "strong_disamb", 1.0, cid[top[0]]
                elif ty:
                    stats["skip_near"] += 1
                    continue
                else:
                    tier, w, label = "none", 0.5, "NONE"
                stats[f"{part}_{tier}"] += 1
                rows[part].append({**base, "split": part, "label": label, "tier": tier, "weight": w})
    for name, rs in rows.items():
        with open(OUT / f"{name}.jsonl", "w", encoding="utf-8") as fo:
            for r in rs:
                fo.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(OUT / "cells_latex.jsonl", "w", encoding="utf-8") as fo:
        for c in cells_out:
            fo.write(json.dumps(c, ensure_ascii=False) + "\n")
    summ = {"stats": dict(stats), "holdout_papers": hold, "n": {k: len(v) for k, v in rows.items()},
            "cells": len(cells_out)}
    (OUT / "summary.json").write_text(json.dumps(summ, indent=1), encoding="utf-8")
    print(json.dumps(summ, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["dump", "build"])
    ap.add_argument("--split", choices=["dev", "val"])          # never test
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    if a.cmd == "dump":
        od = DUMP / a.split
        od.mkdir(parents=True, exist_ok=True)
        ids = json.load(open(HERE / "splits.json"))[a.split]
        with ProcessPoolExecutor(a.workers) as ex:
            for pid, st in ex.map(_dump, [(p, od) for p in ids]):
                print(pid, st, flush=True)
    else:
        build()


if __name__ == "__main__":
    main()
