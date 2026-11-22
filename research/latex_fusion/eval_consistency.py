"""Consistency evaluation with .tex + PDF input: E1 (PDF), E2 (LaTeX), E3 (PDF + LaTeX), same injected errors.

  python eval_consistency.py run   --split test [--workers 3] [--limit N] [--out results/test_v1]
  python eval_consistency.py score --out results/test_v1

There are no human labels of real inconsistencies in these papers, so the ground truth is built: a known error is
injected into an otherwise unchanged paper (as in research/consistency_bench/make_synth.py) and the module must find
it. The same error is put into BOTH sources at the same place, after reading, so layout and parsing stay real:
  PDF   the word holding the value is edited (the platform reads the edited words);
  LaTeX the aligned sentence / table cell text of the parsed source is edited.

Sites (one paper gives up to 2 "table", 3 "text" and 2 "text_text" errors, seed 2026):
  - a decimal value (>= 3 digits, no ±) in a body sentence that occurs in no other sentence,
  - equal to exactly ONE table cell of the paper (plain number equality, no matcher involved),
  - the PDF sentence is aligned to a LaTeX sentence (ratio >= 0.85) that holds the value once, and the PDF cell is
    aligned exactly to a LaTeX cell holding it; the PDF value is one word in the sentence and one word in the cell.
  Requiring both sources keeps the three experiments on the same errors; how many make_synth-style sites this drops
  is reported.
Error kinds:
  text   the sentence value is changed (the text no longer matches the table): A-type, text -> table.
  table  the table cell is changed (the text still says the old value): B-type, table -> text.
  The new value (digit swap, last digit, first decimal) occurs nowhere else in either source.

Scores, per experiment:
  caught      a finding holds both the new value and the value on the other side (the table cell for "text", the
              sentence value for "table");
  value_only  a finding holds the new value only;
  clean findings / unrelated findings: findings on the clean paper, and findings on the injected paper that do not
              hold the new value. Without human labels they cannot be split into true and false alarms; they are
              reported as counts.
"""
from __future__ import annotations

import argparse, contextlib, copy, io, json, random, re, sys, time, traceback
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "platform" / "backend" / "src"))
sys.path.insert(0, str(ROOT / "research" / "consistency_bench"))

D = ROOT / "research" / "datasets"
OUT = D / "LatexPDF_v1"
MODES = ("pdf", "latex", "fused")
NUM_TOKEN = r"(?<![\d.]){}(?![\d])"


def digits(s):
    return re.sub(r"\D", "", s)


def perturb(num: str, rng: random.Random, forbidden: set) -> tuple[str, str] | None:
    """'92.31' -> '92.13' / '92.32' / '92.41' ... ; never a value in `forbidden` (as in make_synth.perturb)."""
    cands = []
    if len(num) >= 2 and num[-1] != num[-2] and num[-2].isdigit():
        cands.append(("swap_last_digits", num[:-2] + num[-1] + num[-2]))
    for d in (1, 2, 3):
        cands.append(("last_digit", num[:-1] + str((int(num[-1]) + d) % 10)))
    if "." in num:
        i = num.index(".") + 1
        cands.append(("first_decimal", num[:i] + str((int(num[i]) + rng.choice((1, 2, 3))) % 10) + num[i + 1:]))
    rng.shuffle(cands)
    for kind, new in cands:
        try:
            if float(new) in forbidden or float(new) == float(num):
                continue
        except ValueError:
            continue
        return kind, new
    return None


def num(s):
    s = re.sub(r"(\d)\s*\.\s*(\d)", lambda m: m.group(1) + "." + m.group(2), str(s))
    m = re.search(r"[-+]?\d+(?:\.\d+)?", s.replace(",", ""))
    return float(m.group(0)) if m else None


def same(a, b):
    return a is not None and b is not None and any(abs(x - b) <= max(1e-9, abs(b) * 1e-6) for x in (a, a * 100, a / 100))


def finding_values(rep):
    return [{"verdict": f["verdict"], "title": f["title"],
             "claims": [(c.get("page"), c.get("display") or c.get("value_text"), c.get("record_kind"))
                        for c in f["claims"]]} for f in rep.get("findings") or []]


# ---------------------------------------------------------------- sites

def select_sites(pid: str, seed: int):
    """Clean PDF words, sites, and the forbidden values. Needs the LaTeX parse and the alignment of the paper."""
    import unified as U
    from paperguard.consistency.document import words_from_pdf, attach_labels, sentences
    from paperguard.consistency.tables import build_tables
    from paperguard.consistency.numbers import find_numbers
    loaded = U.load(pid)
    paper, doc, al, pdf = loaded
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        words = words_from_pdf(pdf)
        w_read = copy.deepcopy(words)
        sents = sentences(paper, attach_labels(paper, w_read))
        tables = build_tables(paper, w_read, pdf)
    s_map = {}
    for x in al["sentences"]:
        if x["status"] in ("aligned", "fuzzy") and (x["pdf"] not in s_map or x["ratio"] > s_map[x["pdf"]][1]):
            s_map[x["pdf"]] = (x["latex"], x["ratio"])
    c_map = {(m["pdf"]["table"], m["pdf"]["row"], m["pdf"]["col"]): m["latex"] for m in al["cells"]
             if m["match"] in ("exact_unique", "exact_struct")}
    cells = [(t, c) for t in tables for c in t.cells if c.value is not None]
    seen = Counter(s.text[a:b].strip() for s in sents for a, b, _ in find_numbers(s.text))
    stats = Counter()
    sites = []
    for j, s in enumerate(sents):
        if s.section_kind in ("related_work", "references", "back"):
            continue
        for st, en, n in find_numbers(s.text):
            vt = s.text[st:en].strip()
            if n.decimals < 1 or len(digits(vt)) < 3 or "±" in vt:
                continue
            same_c = [(t, c) for t, c in cells if abs(c.value.value - n.value) < 1e-12 and c.value.decimals == n.decimals]
            if not same_c and seen.get(vt, 0) < 2:
                continue                                  # the value must be stated somewhere else: a cell or a sentence
            ws = [w for a, b, w in s.spans if a < en and b > st]
            if len(ws) != 1 or digits(vt) not in digits(ws[0].text):
                continue
            w = ws[0]
            cx, cy = (w.bbox[0] + w.bbox[2]) / 2, (w.bbox[1] + w.bbox[3]) / 2
            if any(t.page == w.page and t.bbox[0] - 2 <= cx <= t.bbox[2] + 2 and t.bbox[1] - 2 <= cy <= t.bbox[3] + 2
                   for t in tables) or w.label in ("table", "figure", "caption", "equation"):
                continue
            if len(find_numbers(s.text)) > 6:
                continue
            stats["candidates"] += 1
            m_core = re.search(r"\d*\.\d+", vt)
            if not m_core:
                continue
            core = m_core.group(0)
            pat = NUM_TOKEN.format(re.escape(core))
            # both sources: an aligned (or fuzzy-aligned) LaTeX sentence holding the value once, and where the value
            # is stated elsewhere, the same place in LaTeX too (an exactly aligned cell / another LaTeX sentence)
            if j not in s_map:
                stats["drop_sentence_not_aligned"] += 1
                continue
            li = s_map[j][0]
            if len(re.findall(pat, doc["sentences"][li]["text"])) != 1:
                stats["drop_value_not_in_latex_sentence"] += 1
                continue
            linked = [(t, c, c_map[(t.table_id, c.row, c.col)]) for t, c in same_c
                      if (t.table_id, c.row, c.col) in c_map and re.search(pat, c_map[(t.table_id, c.row, c.col)]["text"] or "")]
            other_l = sum(1 for k, x in enumerate(doc["sentences"]) if k != li and not x["in_appendix"]
                          and re.search(pat, x["text"]))
            if same_c and not linked:
                stats["drop_cell_not_aligned"] += 1
                continue
            if not same_c and (seen.get(vt, 0) < 2 or other_l < 1):
                stats["drop_other_sentence_not_in_latex"] += 1
                continue
            site = {"value": core, "pdf_sentence": j, "latex_sentence": li, "sentence": s.text,
                    "section": s.section_kind, "page": w.page, "sent_word": (w.page, w.order),
                    "n_cells_with_value": len(same_c), "n_other_sentences": seen.get(vt, 0) - 1,
                    "table": linked[0][0].label if linked else None,
                    "row_label": linked[0][1].row_label if linked else None,
                    "col_header": " / ".join(linked[0][1].col_header or []) if linked else None}
            # a table error needs the value in ONE cell and no other sentence (else the text still matches it)
            if len(same_c) == 1 and seen.get(vt, 0) == 1:
                t, c, lc = linked[0]
                cw = [x for x in w_read.get(t.page, []) if c.bbox[0] - 1 <= (x.bbox[0] + x.bbox[2]) / 2 <= c.bbox[2] + 1
                      and c.bbox[1] - 1 <= (x.bbox[1] + x.bbox[3]) / 2 <= c.bbox[3] + 1
                      and len(re.findall(pat, x.text)) == 1]
                if len(cw) == 1:
                    site.update({"cell_word": (t.page, cw[0].order), "pdf_cell": [t.table_id, c.row, c.col],
                                 "latex_cell": [lc["table_id"], lc["row"], lc["col"], lc.get("part", -1)]})
            stats["sites"] += 1
            sites.append(site)
    # every number either source prints: a new value must be none of them
    forbidden = set()
    for ws in words.values():
        for x in ws:
            for m in re.finditer(r"\d+(?:\.\d+)?", x.text):
                forbidden.add(float(m.group(0)))
    for s in doc["sentences"]:
        for m in re.finditer(r"\d+(?:\.\d+)?", s["text"]):
            forbidden.add(float(m.group(0)))
    for t in doc["tables"]:
        for c in t["cells"]:
            for m in re.finditer(r"\d+(?:\.\d+)?", c["text"]):
                forbidden.add(float(m.group(0)))
    rng = random.Random(f"{seed}:{pid}")
    rng.shuffle(sites)
    chosen, used = [], set()
    for kind, k in (("table", 2), ("text", 3), ("text_text", 2)):     # table first: it needs the rarest sites
        for sd in sites:
            if sum(1 for x in chosen if x["kind"] == kind) >= k:
                break
            if sd["value"] in used or (kind == "table" and "cell_word" not in sd) \
                    or (kind == "text" and not sd["table"]) or (kind == "text_text" and sd["table"]):
                continue
            p = perturb(sd["value"], rng, forbidden)
            if p is None:
                continue
            used.add(sd["value"])
            chosen.append({**sd, "kind": kind, "perturbation": p[0], "new": p[1]})
    return loaded, words, chosen, dict(stats)


def inject_pdf(words: dict, site: dict) -> dict:
    w2 = copy.deepcopy(words)
    page, order = site["cell_word"] if site["kind"] == "table" else site["sent_word"]
    w = next(x for x in w2[page] if x.order == order)
    w.text = re.sub(NUM_TOKEN.format(re.escape(site["value"])), site["new"], w.text, count=1)
    return w2


def inject_latex(doc: dict, site: dict) -> dict:
    d2 = copy.deepcopy(doc)
    pat = NUM_TOKEN.format(re.escape(site["value"]))
    if site["kind"] != "table":
        s = d2["sentences"][site["latex_sentence"]]
        s["text"] = re.sub(pat, site["new"], s["text"], count=1)
    else:
        tid, row, col, part = site["latex_cell"]
        t = next(t for t in d2["tables"] if t["table_id"] == tid)
        c = next(c for c in t["cells"] if c["row"] == row and c["col"] == col and c.get("part", -1) == part)
        c["text"] = re.sub(pat, site["new"], c["text"], count=1)
    return d2


# ---------------------------------------------------------------- one paper

def one(args):
    pid, out_dir, seed, modes, vf = (tuple(args) + (MODES, False))[:5]
    dst = Path(out_dir) / "runs" / f"{pid}.json"
    if dst.exists():
        return pid, "cached"
    import unified as U
    from paperguard.consistency import ttg_linker as TL
    TL.VALUE_FIRST = vf
    rec = {"pdf_id": pid, "value_first": vf}
    t0 = time.time()
    try:
        loaded, words, sites, stats = select_sites(pid, seed)
        rec["sites"], rec["site_stats"] = sites, stats
        rec["modes"] = {}
        for mode in modes:
            r = {"clean": finding_values(U.run_mode(pid, mode, words=words if mode != "latex" else None,
                                                    loaded=loaded)), "injected": []}
            for sd in sites:
                if mode == "latex":
                    rep = U.run_mode(pid, mode, doc=inject_latex(loaded[1], sd), loaded=loaded)
                else:
                    rep = U.run_mode(pid, mode, words=inject_pdf(words, sd), loaded=loaded)
                r["injected"].append(finding_values(rep))
            rec["modes"][mode] = r
    except Exception:
        rec["error"] = traceback.format_exc(limit=4)
    rec["seconds"] = round(time.time() - t0, 1)
    dst.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    return pid, ("error" if "error" in rec else f"{len(rec['sites'])} sites")


# ---------------------------------------------------------------- scoring

def outcome(site: dict, findings: list) -> str:
    new = float(site["new"])
    other = float(site["value"])
    hit = "missed"
    for f in findings:
        vals = [num(v) for _, v, _ in f["claims"]]
        if any(same(v, new) for v in vals):
            if any(same(v, other) for v in vals):
                return "caught"
            hit = "value_only"
    return hit


def score(out_dir: Path) -> dict:
    runs = [json.load(open(p, encoding="utf-8")) for p in sorted((out_dir / "runs").glob("*.json"))]
    ok = [r for r in runs if "error" not in r]
    summ = {"papers": len(runs), "errors": [r["pdf_id"] for r in runs if "error" in r],
            "papers_with_sites": sum(1 for r in ok if r["sites"]),
            "site_stats": dict(sum((Counter(r["site_stats"]) for r in ok), Counter())),
            "injected": dict(Counter(s["kind"] for r in ok for s in r["sites"]))}
    per_mode = {}
    modes = [m for m in MODES if ok and m in ok[0]["modes"]]
    for mode in modes:
        res = defaultdict(Counter)
        clean = unrelated = 0
        for r in ok:
            m = r["modes"][mode]
            clean += len(m["clean"])
            for sd, fs in zip(r["sites"], m["injected"]):
                o = outcome(sd, fs)
                res[sd["kind"]][o] += 1
                res["all"][o] += 1
                unrelated += sum(1 for f in fs if not any(same(num(v), float(sd["new"])) for _, v, _ in f["claims"]))
        n = sum(res["all"].values())
        per_mode[mode] = {
            "caught": res["all"]["caught"], "value_only": res["all"]["value_only"], "missed": res["all"]["missed"],
            "n": n, "recall_caught": round(res["all"]["caught"] / n, 3) if n else None,
            "recall_any": round((res["all"]["caught"] + res["all"]["value_only"]) / n, 3) if n else None,
            "by_kind": {k: dict(v) for k, v in res.items() if k != "all"},
            "clean_findings": clean, "clean_papers": len(ok),
            "unrelated_findings_on_injected": unrelated}
    summ["modes"] = per_mode
    # paired view: which errors each experiment catches
    pairs = Counter()
    for r in ok:
        for k, sd in enumerate(r["sites"]):
            key = tuple(outcome(sd, r["modes"][m]["injected"][k]) == "caught" for m in modes)
            pairs["".join("1" if x else "0" for x in key)] += 1
    summ["caught_pattern_pdf_latex_fused"] = dict(pairs)
    return summ


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "score"])
    ap.add_argument("--split", default="test", choices=["dev", "val", "test"])
    ap.add_argument("--out", default=None)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--ids", nargs="*", default=None)
    ap.add_argument("--modes", nargs="*", default=list(MODES))
    ap.add_argument("--vf", action="store_true", help="value-first TTG decision (phase 1)")
    a = ap.parse_args()
    out = Path(a.out or HERE / "results" / f"{a.split}_v1")
    if a.cmd == "run":
        (out / "runs").mkdir(parents=True, exist_ok=True)
        ids = a.ids or json.load(open(HERE / "splits.json"))[a.split]
        ids = ids[: a.limit or None]
        with ProcessPoolExecutor(a.workers) as ex:
            for k, (pid, msg) in enumerate(ex.map(one, [(p, out, a.seed, tuple(a.modes), a.vf) for p in ids])):
                print(f"[{k + 1}/{len(ids)}] {pid} {msg}", flush=True)
    s = score(out)
    (out / "summary.json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
