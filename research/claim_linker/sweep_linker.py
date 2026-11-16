"""Collect every linker decision on the benchmarks, then sweep its thresholds.

  python sweep_linker.py collect <model_dir> <out.json> [--tm gt.json tm_ids.txt jobs_dir] [--synth synth_gt_runs ir_dir pdf_dir]
                                                   [--corpus jobs_dir tm_ids.txt]
  python sweep_linker.py sweep <out.json>

A decision = one sentence value scored by the linker (values the table-anchored rules did not pin). It is an error
caught when it is a mismatch whose sentence value / cell value are the injected value / the original cell value of
a ground-truth error; every other mismatch is a false alarm (the corpus and the clean synthetic papers are taken as
correct papers).
"""
import contextlib
import copy
import io
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
BACKEND = HERE.parents[2] / "platform" / "backend"
sys.path.insert(0, str(BACKEND / "src"))
sys.path.insert(0, str(HERE.parents[1] / "consistency_bench"))


def num(s):
    s = re.sub(r"(\d)\s*\.\s*(\d)", r"\1.\2", str(s))
    m = re.search(r"[-+]?\d+(?:[.,]\d+)?", s.replace(",", ""))
    return float(m.group(0)) if m else None


def same(a, b):
    return a is not None and b is not None and any(abs(x - b) <= max(1e-9, abs(b) * 1e-6) for x in (a, a * 100, a / 100))


def run(paper, pdf, words=None):
    import paperguard.consistency as C
    from paperguard.consistency import linker as L
    L.TRACE = []
    orig = C.words_from_pdf
    if words is not None:
        C.words_from_pdf = lambda _p: words
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            C.check_paper(paper, pdf_path=pdf, source="rules")
    finally:
        C.words_from_pdf = orig
    return [{k: v for k, v in d.items() if k != "text"} | {"sent": d["text"][:200]} for d in L.TRACE]


def collect(model_dir, out, args):
    os.environ["PAPERGUARD_LINKER_DIR"] = model_dir
    from paperguard.consistency import linker as L
    assert L.get_linker() is not None, "no linker model"
    from paperguard.consistency.document import words_from_pdf
    res = {"tm": [], "synth_inj": [], "synth_clean": [], "corpus": []}
    if "--tm" in args:
        i = args.index("--tm")
        gt_p, ids_p, jobs = args[i + 1:i + 4]
        gt = json.load(open(gt_p, encoding="utf-8"))
        ids = {re.search(r"(TC\d+)", l.split()[1]).group(1): l.split()[0] for l in open(ids_p) if l.strip()}
        for tc, jid in sorted(ids.items()):
            jd = Path(jobs) / jid
            r = json.load(open(jd / "result.json", encoding="utf-8"))
            if (r.get("format") or {}).get("rejected"):
                continue
            ds = run(r["paper"], str(jd / "input.pdf"))
            for d in ds:
                d["paper"] = tc
                d["gt"] = next((g["id"] for g in gt if g["case"] == tc and d["page"] == g["claim_page"]
                                and same(num(d["value"]), num(g["claim_val"])) and same(num(d["cell"]), num(g["evid_val"]))), None)
            res["tm"] += ds
            print("tm", tc, len(ds), flush=True)
    if "--synth" in args:
        i = args.index("--synth")
        runs, ir_dir, pdf_dir = args[i + 1:i + 4]
        for p in sorted(Path(runs).glob("*.json")):
            r = json.load(open(p, encoding="utf-8"))
            if "gt" not in r:
                continue
            pid, g = r["paper_id"], r["gt"]
            ir = json.load(open(Path(ir_dir) / f"{pid}.json", encoding="utf-8"))
            pdf = str(Path(pdf_dir) / f"{pid}.pdf")
            words = words_from_pdf(pdf)
            for d in run(ir, pdf, words):
                d["paper"] = pid
                res["synth_clean"].append(d)
            w2 = copy.deepcopy(words)
            bx = g["claim_bbox"]
            tgt = min(w2[g["claim_page"]], key=lambda w: sum(abs(a - b) for a, b in zip(w.bbox, bx)))
            tgt.text = tgt.text.replace(g["evid_val"], g["claim_val"], 1)
            for d in run(ir, pdf, w2):
                d["paper"] = pid
                d["gt"] = pid if (d["page"] == g["claim_page"] and same(num(d["value"]), num(g["claim_val"]))
                                  and same(num(d["cell"]), num(g["evid_val"]))) else None
                res["synth_inj"].append(d)
            print("synth", pid, flush=True)
    if "--corpus" in args:
        i = args.index("--corpus")
        jobs, ids_p = args[i + 1:i + 3]
        tm = {l.split()[0] for l in open(ids_p) if l.strip()}
        for jd in sorted(Path(jobs).iterdir()):
            if jd.name in tm or not (jd / "result.json").exists() or not (jd / "input.pdf").exists():
                continue
            try:
                r = json.load(open(jd / "result.json", encoding="utf-8"))
                if (r.get("format") or {}).get("rejected") or "paper" not in r:
                    continue
                ds = run(r["paper"], str(jd / "input.pdf"))
            except Exception as e:
                print("corpus error", jd.name, e)
                continue
            for d in ds:
                d["paper"] = jd.name
            res["corpus"] += ds
            print("corpus", jd.name, len(ds), flush=True)
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False)


def emitted(d, P, M, A):
    return not d["agrees"] and d["p"] >= P and d["p"] - d["second"] >= M and d["p_agree"] < A


def sweep(out):
    res = json.load(open(out, encoding="utf-8"))
    print({k: len(v) for k, v in res.items()})
    rows = []
    for P in (0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 0.98):
        for M in (0.0, 0.3, 0.5, 0.7, 0.9):
            for A in (0.02, 0.05, 0.1):
                if M > P:
                    continue
                tm = {d["gt"] for d in res["tm"] if d.get("gt") and emitted(d, P, M, A)}
                tm_fp = sum(1 for d in res["tm"] if not d.get("gt") and emitted(d, P, M, A))
                sy = {d["gt"] for d in res["synth_inj"] if d.get("gt") and emitted(d, P, M, A)}
                sy_fp = sum(1 for d in res["synth_clean"] if emitted(d, P, M, A))
                co_fp = sum(1 for d in res["corpus"] if emitted(d, P, M, A))
                rows.append((P, M, A, len(tm), tm_fp, len(sy), sy_fp, co_fp))
    print("p_link margin p_agree | TM caught / other TM alarms | synth caught / clean-synth alarms | corpus alarms")
    for r in rows:
        print("%.2f %.1f %.2f | %3d / %3d | %3d / %3d | %3d" % r)
    # every GT decision, to see what the linker said on the misses
    for d in res["tm"] + res["synth_inj"]:
        if d.get("gt"):
            print("GT", d["gt"], d["value"], "->", d["cell"], f"p={d['p']:.2f} 2nd={d['second']:.2f} agree={d['p_agree']:.2f}",
                  d["table"], d["row"][:30], "|", d["col"][:30])


if __name__ == "__main__":
    if sys.argv[1] == "collect":
        collect(sys.argv[2], sys.argv[3], sys.argv[4:])
    else:
        sweep(sys.argv[2])
