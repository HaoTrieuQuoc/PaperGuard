"""Score / re-run the synthetic benchmark.

  python eval_synth.py score <runs_dir>                 # score reports saved by make_synth.py (or by `rerun`)
  python eval_synth.py rerun <runs_dir> <ir_dir> <pdf_dir> <new_runs_dir>
        # frozen ground truth: re-applies each saved error (same word, same new value) with the CURRENT code
A caught error ("strict") is a finding holding the injected value on its page AND the original table value;
"claim_only" holds the injected value only. False positives: findings on the clean papers, and findings on the
injected papers that do not involve the injected value.
"""
import contextlib
import copy
import io
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()


def num(s):
    s = re.sub(r"(\d)\s*\.\s*(\d)", lambda m: m.group(1) + "." + m.group(2), str(s))
    m = re.search(r"[-+]?\d+(?:[.,]\d+)?", s.replace(",", ""))
    return float(m.group(0)) if m else None


def same(a, b):
    return a is not None and b is not None and any(abs(x - b) <= max(1e-9, abs(b) * 1e-6) for x in (a, a * 100, a / 100))


def score(runs):
    n = strict = claim = 0
    fp_clean = fp_inj = n_clean = 0
    by_kind = {}
    for p in sorted(Path(runs).glob("*.json")):
        r = json.load(open(p, encoding="utf-8"))
        if "clean" in r:
            n_clean += 1
            fp_clean += len(r["clean"])
        if "gt" not in r:
            continue
        g = r["gt"]
        n += 1
        cv, ev = num(g["claim_val"]), num(g["evid_val"])
        hit = None
        for f in r.get("injected") or []:
            vals = [(pg, num(v)) for pg, v, _ in f["claims"]]
            has_c = any(pg == g["claim_page"] and same(v, cv) for pg, v in vals)
            if has_c and any(same(v, ev) for _, v in vals):
                hit = "strict"
                break
            if has_c:
                hit = hit or "claim_only"
        strict += hit == "strict"
        claim += hit == "claim_only"
        k = by_kind.setdefault(g["kind"], [0, 0])
        k[0] += 1
        k[1] += hit == "strict"
        fp_inj += sum(1 for f in r.get("injected") or []
                      if not any(pg == g["claim_page"] and same(num(v), cv) for pg, v, _ in f["claims"]))
    print(f"errors {n} | caught (value + table cell) {strict} ({100 * strict / max(1, n):.1f}%) | value only {claim} | "
          f"missed {n - strict - claim}")
    print(f"false positives: {fp_clean} findings on {n_clean} clean papers; {fp_inj} unrelated findings on injected papers")
    print("by error kind:", {k: f"{v[1]}/{v[0]}" for k, v in by_kind.items()})


def rerun(runs, ir_dir, pdf_dir, out):
    sys.path.insert(0, str(HERE.parent))
    import make_synth as M
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for p in sorted(Path(runs).glob("*.json")):
        r = json.load(open(p, encoding="utf-8"))
        dst = out / p.name
        if dst.exists():
            continue
        pid = r["paper_id"]
        rec = {"paper_id": pid}
        ir_p, pdf = Path(ir_dir) / f"{pid}.json", Path(pdf_dir) / f"{pid}.pdf"
        if "error" in r or not ir_p.exists():
            rec["error"] = r.get("error", "no IR")
        else:
            ir = json.load(open(ir_p, encoding="utf-8"))
            words = M.words_from_pdf(str(pdf))
            rec["clean"] = M.finding_values(M.run(ir, str(pdf), words))
            if "gt" in r:
                g = r["gt"]
                w2 = copy.deepcopy(words)
                bx = g["claim_bbox"]
                tgt = min(w2[g["claim_page"]], key=lambda w: sum(abs(a - b) for a, b in zip(w.bbox, bx)))
                tgt.text = tgt.text.replace(g["evid_val"], g["claim_val"], 1)
                rec["gt"] = g
                rec["injected"] = M.finding_values(M.run(ir, str(pdf), w2))
        dst.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        print(pid, "GT" if "gt" in rec else "--", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "score":
        score(sys.argv[2])
    else:
        rerun(*sys.argv[2:6])
