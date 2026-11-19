"""Synthetic Consistency benchmark ("Test_Synth"), independent of the claim matcher.

Selection: a body sentence holds a decimal value (>= 3 digits) that equals exactly ONE table cell of the same paper
(plain string/number equality, no matcher involved) and occurs in no other sentence. One such value per paper.
Injection: the value's word is changed after PDF reading (digit swap / last digit / first decimal), so layout, tables
and reading order stay real; the new value equals no cell of that table.
Each paper is checked twice: clean (false positives) and with the error (detection).

Usage: python make_synth.py <ir_dir> <pdf_dir> <out_dir> [--limit N] [--seed S]
    ir_dir: PaperIR JSONs (<paper_id>.json, e.g. from research/facttagger/dataset_v3/build_distant.py)
Writes <out_dir>/synth_gt.jsonl and <out_dir>/runs/<paper_id>.json (both reports). Resumable.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import io
import json
import random
import re
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "platform" / "backend"
sys.path.insert(0, str(BACKEND / "src"))
import paperguard.consistency as C                 # noqa: E402
from paperguard.consistency import anchor          # noqa: E402
from paperguard.consistency.document import words_from_pdf  # noqa: E402
from paperguard.consistency.numbers import find_numbers     # noqa: E402

CAP = {}
_orig_anchor = anchor.anchor_claims


def _spy(tables, sents, agree, *args, **kw):
    CAP["tables"], CAP["sents"] = tables, sents
    return _orig_anchor(tables, sents, agree, *args, **kw)


anchor.anchor_claims = _spy


def run(ir, pdf, words):
    C.words_from_pdf = lambda _p: words             # check_paper reads the (possibly edited) words
    with contextlib.redirect_stdout(io.StringIO()):
        return C.check_paper(ir, pdf_path=pdf, source="rules")


def digits(s):
    return re.sub(r"\D", "", s)


def perturb(txt, rng, forbidden):
    """'92.31' -> '92.13' / '92.32' / '92.41' ...; never a value in `forbidden`."""
    m = re.search(r"\d+\.\d+|\d+", txt)
    num = m.group(0)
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
        return kind, txt[:m.start()] + new + txt[m.end():], num, new
    return None


def candidates(tables, sents):
    cells = [(t, c) for t in tables for c in t.cells if c.value is not None]
    seen = {}
    for s in sents:
        for st, en, n in find_numbers(s.text):
            seen.setdefault(s.text[st:en].strip(), 0)
            seen[s.text[st:en].strip()] += 1
    out = []
    for s in sents:
        if s.section_kind in ("related_work", "references", "back"):
            continue
        for st, en, n in find_numbers(s.text):
            vt = s.text[st:en].strip()
            if n.decimals < 1 or len(digits(vt)) < 3 or seen.get(vt, 0) != 1 or "±" in vt:
                continue
            same = [(t, c) for t, c in cells if abs(c.value.value - n.value) < 1e-12 and c.value.decimals == n.decimals]
            if len(same) != 1:
                continue
            ws = [w for a, b, w in s.spans if a < en and b > st]
            if len(ws) != 1 or digits(vt) not in digits(ws[0].text):
                continue
            w = ws[0]
            cx, cy = (w.bbox[0] + w.bbox[2]) / 2, (w.bbox[1] + w.bbox[3]) / 2
            if any(t.page == w.page and t.bbox[0] - 2 <= cx <= t.bbox[2] + 2 and t.bbox[1] - 2 <= cy <= t.bbox[3] + 2
                   for t in tables) or w.label in ("table", "figure", "caption", "equation"):
                continue                                     # a table note or a caption, not a sentence of the text
            if len(find_numbers(s.text)) > 6:
                continue                                     # a run of numbers is a flattened table, not prose
            t, c = same[0]
            out.append({"sent": s, "span": (st, en), "value_text": vt, "word": ws[0], "table": t, "cell": c})
    return out


def finding_values(rep):
    out = []
    for f in rep.get("findings") or []:
        out.append({"verdict": f["verdict"], "title": f["title"],
                    "claims": [(c.get("page"), c.get("display") or c.get("value_text"), c.get("record_kind"))
                               for c in f["claims"]]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ir_dir")
    ap.add_argument("pdf_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--seed", type=int, default=13)
    a = ap.parse_args()
    out = Path(a.out_dir)
    (out / "runs").mkdir(parents=True, exist_ok=True)
    irs = sorted(Path(a.ir_dir).glob("*.json"))
    if a.limit:
        irs = irs[:a.limit]
    for k, p in enumerate(irs):
        pid = p.stem
        dst = out / "runs" / f"{pid}.json"
        if dst.exists():
            continue
        pdf = Path(a.pdf_dir) / f"{pid}.pdf"
        rec = {"paper_id": pid}
        try:
            ir = json.load(open(p, encoding="utf-8"))
            words = words_from_pdf(str(pdf))
            clean = run(ir, str(pdf), words)
            rec["clean"] = finding_values(clean)
            cands = candidates(CAP.get("tables") or [], CAP.get("sents") or [])
            rng = random.Random(f"{a.seed}:{pid}")
            rng.shuffle(cands)
            for cd in cands:
                forb = {c.value.value for c in cd["table"].cells if c.value is not None}
                pert = perturb(cd["word"].text, rng, forb)
                if pert is None:
                    continue
                kind, new_word, old_num, new_num = pert
                w2 = copy.deepcopy(words)
                target = next(w for w in w2[cd["word"].page] if w.order == cd["word"].order)
                target.text = new_word
                bad = run(ir, str(pdf), w2)
                rec["gt"] = {"paper_id": pid, "kind": kind, "claim_page": cd["word"].page,
                             "claim_bbox": [round(v, 2) for v in cd["word"].bbox], "claim_val": new_num, "evid_val": old_num,
                             "sentence": cd["sent"].text, "section": cd["sent"].section_kind,
                             "evid_table": cd["table"].label, "evid_page": cd["table"].page,
                             "evid_row": cd["cell"].row_label, "evid_col": " / ".join(cd["cell"].col_header or [])}
                rec["injected"] = finding_values(bad)
                break
        except Exception as e:                       # one bad paper must not stop the batch
            rec["error"] = f"{type(e).__name__}: {e}"
        dst.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        print(f"[{k + 1}/{len(irs)}] {pid} {'GT' if 'gt' in rec else '--'} {rec.get('error', '')}", flush=True)


if __name__ == "__main__":
    main()
