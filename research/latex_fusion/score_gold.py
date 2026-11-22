"""Step 5: claim-to-cell and fact-extraction scores of E1 (pdf) / E2 (latex) / E3 (fused) on labelled mentions.

  python score_gold.py predict --split val [--workers 2]   -> LatexPDF_v1/gold/<split>/pred/<pid>.json
  python score_gold.py score   --split val                 -> LatexPDF_v1/gold/<split>/scores.json

Predictions are read from a clean run of check_paper (no injected error): every text claim the module builds, and
the table cell it was compared with (a supported pair or a text-table finding pair). A LaTeX cell (E2) is mapped to
its PDF cell through the exact cell alignment; a LaTeX sentence is mapped to its PDF sentence through the sentence
alignment, so the three experiments are scored on the same mentions and the same cells.

Labels (labels.jsonl, one row per mention of candidates.jsonl):
  fact   "result" (a performance number of a method / setting: in a table or not), "other" (a hyper-parameter,
         size, cost, threshold, dataset statistic, a value of an equation ...)
  cells  the cells the sentence reports (PDF [table_id, row, col], or ["latex", table_id, row, col, part] for a
         LaTeX cell with no PDF twin); several when the same result is printed in several tables; [] = NONE

Scores:
  claim-to-cell  pred = the cell a text claim at the mention was compared with; TP = pred is the gold cell,
                 P = TP / mentions with a pred cell, R = TP / mentions with a gold cell.
  fact (result detection)  pred = the module built a result text claim (model and metric found) at the mention,
                 gold = fact == "result"; P / R / F1 over mentions.
"""
from __future__ import annotations

import argparse, contextlib, io, json, re, sys, traceback
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))
OUT = ROOT / "research" / "datasets" / "LatexPDF_v1"
MODES = ("pdf", "latex", "fused")
NUM_TOKEN = r"(?<![\d.]){}(?![\d])"


def _occ(text: str, core: str, start: int) -> int:
    """Which occurrence of `core` in `text` starts at / covers `start`."""
    k = 0
    for m in re.finditer(NUM_TOKEN.format(re.escape(core)), text):
        if m.end() > start:
            return k
        k += 1
    return -1


def predict_one(pid: str, vf: bool = False, modes=MODES) -> dict:
    import unified as U
    from paperguard.consistency import checker, ttg_linker as TL
    TL.VALUE_FIRST = vf
    from paperguard.consistency.document import words_from_pdf, attach_labels, sentences
    loaded = U.load(pid)
    paper, doc, al, pdf = loaded
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        words = words_from_pdf(pdf)
        pdf_sents = sentences(paper, attach_labels(paper, words))
    pdf_idx = defaultdict(list)
    for j, s in enumerate(pdf_sents):
        pdf_idx[s.text].append(j)
    tex_idx = defaultdict(list)
    for k, s in enumerate(doc["sentences"]):
        if not s["in_appendix"]:
            tex_idx[s["text"]].append(k)
    s_map = {}
    for x in al["sentences"]:
        if x["status"] in ("aligned", "fuzzy") and (x["latex"] not in s_map or x["ratio"] > s_map[x["latex"]][1]):
            s_map[x["latex"]] = (x["pdf"], x["ratio"])
    # LaTeX platform cell (table-N, row, col) -> LaTeX parse cell -> PDF cell
    l2p = {(m["latex"]["table_id"], m["latex"]["row"], m["latex"]["col"], m["latex"].get("part", -1)):
           (m["pdf"]["table"], m["pdf"]["row"], m["pdf"]["col"]) for m in al["cells"]
           if m["match"] in ("exact_unique", "exact_struct")}
    lt_cells = {}
    for t in U.latex_tables(doc):
        for c in t.cells:
            p = c.prov["latex"]
            lt_cells[(t.table_id, c.row, c.col)] = (p["table_id"], p["row"], p["col"], p["part"])

    out = {"pdf_id": pid, "modes": {}}
    orig_blocks = checker._blocks
    for mode in modes:
        cap = {}

        def blocks(supported, pairs, _cap=cap):
            _cap["supported"] = list(supported)
            _cap["pairs"] = list(pairs)
            return orig_blocks(supported, pairs)
        orig_check = checker.check

        def check(claims, settings, vocab, meta, _cap=cap):
            _cap["claims"] = claims
            _cap["settings"] = settings
            return orig_check(claims, settings, vocab, meta)
        checker._blocks, checker.check = blocks, check
        try:
            U.run_mode(pid, mode, words=None, loaded=loaded)
        finally:
            checker._blocks, checker.check = orig_blocks, orig_check
        link = {}
        for t, c in cap.get("supported", []):
            link.setdefault(id(t), c)
        for a, b, tier, reasons, kind in cap.get("pairs", []):
            if kind.startswith("text_table"):
                link.setdefault(id(a), b)
        rows = []
        for t in [c for c in cap.get("claims", []) if c["record_kind"] == "text"] + \
                [dict(s, _setting=True) for s in cap.get("settings", [])]:
            ev, span = t.get("evidence") or "", t.get("evidence_span")
            m_core = re.search(r"\d*\.\d+", t.get("value_text") or "")
            if not m_core or not span:
                continue
            core = m_core.group(0)
            if mode == "latex":
                js = [s_map[k][0] for k in tex_idx.get(ev, []) if k in s_map]
            else:
                js = pdf_idx.get(ev, [])
            if not js:
                continue
            occ = _occ(ev, core, span[0])
            cell = link.get(id(t)) if not t.get("_setting") else None
            ck = None
            if cell is not None:
                tb = cell.get("table") or {}
                ck = (tb.get("table_id"), tb.get("row"), tb.get("col"))
                if mode == "latex":
                    lk = lt_cells.get(ck)
                    ck = l2p.get(lk) or (("latex",) + tuple(lk) if lk else ("latex-unknown",) + ck)
            rows.append({"pdf_sentence": js[0], "value": core, "occurrence": occ,
                         "setting": bool(t.get("_setting")), "source": t.get("source"),
                         "model": (t.get("model") or {}).get("text"), "metric": (t.get("metric") or {}).get("text"),
                         "dataset": (t.get("dataset") or {}).get("text"),
                         "cell": list(ck) if ck else None})
        out["modes"][mode] = rows
    return out


def _predict(args):
    pid, od, vf, modes = args
    f = od / f"{pid}.json"
    if f.exists():
        return pid, "cached"
    try:
        r = predict_one(pid, vf, modes)
    except Exception:                            # noqa: BLE001
        return pid, traceback.format_exc()[-600:]
    f.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    return pid, "ok"


def prf(tp, n_pred, n_gold):
    p = tp / n_pred if n_pred else 0.0
    r = tp / n_gold if n_gold else 0.0
    return {"tp": tp, "pred": n_pred, "gold": n_gold, "P": round(p, 4), "R": round(r, 4),
            "F1": round(2 * p * r / (p + r), 4) if p + r else 0.0}


def score(split: str, tag: str = "", modes=MODES) -> dict:
    gd = OUT / "gold" / split
    labels = {}
    for line in open(gd / "labels.jsonl", encoding="utf-8"):
        x = json.loads(line)
        labels[x["mid"]] = x
    cands = [json.loads(l) for l in open(gd / "candidates.jsonl", encoding="utf-8")]
    res = {}
    for mode in modes:
        c2c = Counter()
        fact = Counter()
        by_paper = {}
        for m in cands:
            lab = labels.get(m["mid"])
            if lab is None:
                continue
            pid = m["pdf_id"]
            if pid not in by_paper:
                pf = gd / f"pred{tag}" / f"{pid}.json"
                by_paper[pid] = json.load(open(pf, encoding="utf-8"))["modes"][mode] if pf.exists() else None
            preds = by_paper[pid]
            if preds is None:
                c2c["missing_pred_file"] += 1
                continue
            here = [p for p in preds if p["pdf_sentence"] == m["pdf_sentence"] and p["value"] == m["value"]
                    and p["occurrence"] == m["occurrence"]]
            gold = {tuple(c) for c in lab.get("cells") or []}      # the same result printed in several tables
            pred_cell = next((tuple(p["cell"]) for p in here if p["cell"]), None)
            c2c["n"] += 1
            c2c["gold"] += bool(gold)
            c2c["pred"] += pred_cell is not None
            c2c["tp"] += bool(gold) and pred_cell in gold
            c2c["fp_gold_none"] += not gold and pred_cell is not None
            c2c["fp_wrong_cell"] += bool(gold) and pred_cell is not None and pred_cell not in gold
            c2c["gold_latex_only"] += bool(gold) and all(c[0] == "latex" for c in gold)
            is_res = any(not p["setting"] and p["model"] and p["metric"] for p in here)
            g_res = lab["fact"] == "result"
            fact["gold"] += g_res
            fact["pred"] += is_res
            fact["tp"] += g_res and is_res
            fact["any_claim"] += bool(here)
        res[mode] = {"claim_to_cell": {**prf(c2c["tp"], c2c["pred"], c2c["gold"]),
                                       "mentions": c2c["n"], "fp_gold_none": c2c["fp_gold_none"],
                                       "fp_wrong_cell": c2c["fp_wrong_cell"],
                                       "gold_latex_only": c2c["gold_latex_only"]},
                     "fact_result_detection": {**prf(fact["tp"], fact["pred"], fact["gold"]),
                                               "mentions_with_any_claim": fact["any_claim"]}}
    (gd / f"scores{tag}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["predict", "score"])
    ap.add_argument("--split", required=True)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--vf", action="store_true", help="value-first TTG decision (phase 1)")
    ap.add_argument("--tag", default="", help="suffix of the pred dir / scores file, e.g. _vf")
    ap.add_argument("--modes", nargs="*", default=list(MODES))
    a = ap.parse_args()
    if a.cmd == "predict":
        ids = json.load(open(HERE / "splits.json"))[a.split][: a.limit]
        od = OUT / "gold" / a.split / f"pred{a.tag}"
        od.mkdir(parents=True, exist_ok=True)
        with ProcessPoolExecutor(a.workers) as ex:
            for pid, st in ex.map(_predict, [(p, od, a.vf, tuple(a.modes)) for p in ids]):
                print(pid, st, flush=True)
    else:
        print(json.dumps(score(a.split, a.tag, tuple(a.modes)), indent=1))


if __name__ == "__main__":
    main()
