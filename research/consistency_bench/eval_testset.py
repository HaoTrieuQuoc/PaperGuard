"""Score the Consistency module on Test_Matcher v2 (build_testset.py).

  python eval_testset.py <testset_dir> <ir_dir> <pdf_dir> [--out results.json]

Each case runs the module on its paper with the edited value (the PDF words of the original paper, edited at the
same place, so layout and tables stay as read). Per case:
  inconsistent  caught = a finding holds the edited value and the other side's (original) value
                value_only = a finding holds the edited value only
  consistent    false_alarm = a finding holds the text value (at its page)
                verified = the module paired the text value with the other side and found them equal
Reported per bucket and per comparison type (text-table / text-text).
"""
import argparse
import contextlib
import copy
import io
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "platform" / "backend"
sys.path.insert(0, str(BACKEND / "src"))
import paperguard.consistency as C                       # noqa: E402
from paperguard.consistency.document import words_from_pdf  # noqa: E402


def num(s):
    s = re.sub(r"(\d)\s*\.\s*(\d)", r"\1.\2", str(s))
    m = re.search(r"[-+]?\d+(?:[.,]\d+)?", s.replace(",", ""))
    return float(m.group(0)) if m else None


def same(a, b):
    return a is not None and b is not None and any(abs(x - b) <= max(1e-9, abs(b) * 1e-6) for x in (a, a * 100, a / 100))


def apply_edit(words, edit):
    if not edit:
        return words
    w2 = copy.deepcopy(words)
    bx = edit["bbox"]
    cand = [w for w in w2[edit["page"]] if re.sub(r"\D", "", edit["old"]) in re.sub(r"\D", "", w.text)
            and w.bbox[0] < bx[2] + 2 and w.bbox[2] > bx[0] - 2 and w.bbox[1] < bx[3] + 2 and w.bbox[3] > bx[1] - 2]
    if cand:
        tgt = min(cand, key=lambda w: sum(abs(a - b) for a, b in zip(w.bbox, bx)))
        tgt.text = tgt.text.replace(edit["old"], edit["new"], 1)
    return w2


def run(case, ir_dir, pdf_dir):
    pid = case["paper_id"]
    ir = json.load(open(Path(ir_dir) / f"{pid}.json", encoding="utf-8"))
    pdf = str(Path(pdf_dir) / f"{pid}.pdf")
    words = apply_edit(words_from_pdf(pdf), case.get("edit"))
    orig = C.words_from_pdf
    C.words_from_pdf = lambda _p: words
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return C.check_paper(ir, pdf_path=pdf, source="rules", use_linker=False)
    finally:
        C.words_from_pdf = orig


def score_case(case, rep):
    e = case.get("edit")
    tx = case["text"]
    other = case.get("table") or case.get("other_text")
    if case["label"] == "inconsistent":
        new = num(e["new"])
        old_other = num(other["value"]) if e["side"] == "text" else num(tx["value"])
        res = None
        for f in rep.get("findings") or []:
            vals = [(c["page"], num(c.get("value_text") or c.get("display"))) for c in f["claims"]]
            has_new = any(p == e["page"] and same(v, new) for p, v in vals)
            if has_new and any(same(v, old_other) for _, v in vals):
                return "caught"
            if has_new:
                res = "value_only"
        return res or "missed"
    tv = num(tx["value"])
    for f in rep.get("findings") or []:
        if any(c["page"] == tx["page"] and same(num(c.get("value_text") or c.get("display")), tv) for c in f["claims"]):
            return "false_alarm"
    for s in rep.get("supported") or []:
        t = s.get("text") or {}
        if t.get("page") == tx["page"] and same(num(t.get("value_text")), tv):
            return "verified"
    return "silent"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("testset")
    ap.add_argument("ir_dir")
    ap.add_argument("pdf_dir")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    cases = [json.loads(l) for l in open(Path(a.testset) / "gt.jsonl", encoding="utf-8")]
    res = []
    for c in cases:
        try:
            r = score_case(c, run(c, a.ir_dir, a.pdf_dir))
        except Exception as e:
            r = f"error: {type(e).__name__}"
        res.append({"id": c["id"], "bucket": c["bucket"], "comparison": c["comparison"], "label": c["label"], "result": r})
        print(c["id"], c["bucket"], r, flush=True)
    by = defaultdict(Counter)
    for r in res:
        by[(r["bucket"], r["comparison"], r["label"])][r["result"]] += 1
    names = {"A": "text→table edited text", "B": "table→text edited cell", "C": "text↔table consistent",
             "D": "text↔text edited", "E": "text↔text consistent"}
    print("\nbucket                       n   result")
    for (b, comp, lab), cnt in sorted(by.items()):
        print(f"{b} {names[b]:26s} {sum(cnt.values()):3d}   {dict(cnt)}")
    inc = [r for r in res if r["label"] == "inconsistent"]
    con = [r for r in res if r["label"] == "consistent"]
    print(f"\ninconsistent: caught {sum(r['result'] == 'caught' for r in inc)}/{len(inc)}, value only "
          f"{sum(r['result'] == 'value_only' for r in inc)}")
    print(f"consistent: false alarms {sum(r['result'] == 'false_alarm' for r in con)}/{len(con)}, verified "
          f"{sum(r['result'] == 'verified' for r in con)}")
    if a.out:
        json.dump(res, open(a.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
