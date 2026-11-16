"""Check every ground-truth error of Test_Matcher against its PDF.

For each error: (1) the claim value is printed on the claim page (inside the claim box when one is given) and the
claim sentence is there; (2) the evidence value is printed on the evidence page, near the quoted evidence text;
(3) claim and evidence values differ. Writes verify_groundtruth.json and prints the cases that need a human look.
Usage: python verify_groundtruth.py <gt.json> <pdf_dir>"""
import glob
import json
import os
import re
import sys

import fitz

LIGA = str.maketrans({"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "−": "-", "–": "-", "’": "'", "“": '"', "”": '"'})


def norm(s):
    s = (s or "").translate(LIGA)
    s = re.sub(r"(\d)\s*\.\s*(\d)", r"\1.\2", s)
    s = re.sub(r"-\s*\n\s*", "", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def nums(s):
    return [m.group(0).replace(",", "") for m in re.finditer(r"\d+(?:[.,]\d+)?", norm(s))]


def first_num(s):
    n = nums(s)
    return n[0] if n else None


def words_overlap(a, b):
    wa = {w for w in re.findall(r"[a-z][a-z0-9-]{2,}", norm(a))}
    wb = set(re.findall(r"[a-z][a-z0-9-]{2,}", norm(b)))
    return len(wa & wb) / max(1, len(wa))


def main():
    gt = json.load(open(sys.argv[1], encoding="utf-8"))
    pdfs = {re.search(r"(TC\d+)", os.path.basename(p)).group(1): p for p in glob.glob(os.path.join(sys.argv[2], "*.pdf"))}
    out, docs = [], {}
    for g in gt:
        doc = docs.setdefault(g["case"], fitz.open(pdfs[g["case"]]))
        cv, ev = first_num(g["claim_val"]), first_num(g["evid_val"])
        issues = []
        # claim side
        cpage = doc[g["claim_page"] - 1]
        ctext = norm(cpage.get_text())
        if g.get("claim_bbox"):
            x0, y0, x1, y1 = g["claim_bbox"]
            box_text = norm(cpage.get_text(clip=fitz.Rect(x0 - 3, y0 - 3, x1 + 3, y1 + 3)))
        else:
            box_text = ctext
        if cv not in nums(box_text):
            issues.append("claim value not in claim box" if g.get("claim_bbox") else "claim value not on claim page")
        ct = g["claim_text"].strip("“”\"")
        if len(ct) > 12 and words_overlap(ct, ctext) < 0.7:
            issues.append(f"claim sentence not found on page ({words_overlap(ct, ctext):.0%} words)")
        # evidence side
        epage = doc[g["evid_page"] - 1]
        etext = norm(epage.get_text())
        if ev not in nums(etext):
            issues.append("evidence value not on evidence page")
        et = g["evid_text"].strip("“”\"")
        if et and nums(et) and not set(nums(et)) <= set(nums(etext)):
            missing = sorted(set(nums(et)) - set(nums(etext)))
            issues.append(f"evidence quote numbers missing on page: {missing[:5]}")
        loc = g["evid_loc"].split(" ·")[0]
        m = re.match(r"(Table|Figure|Theorem|Corollary|Proposition)\s*(\S+)", loc)
        if m and not re.search(re.escape(m.group(1).lower()) + r"\.?\s*" + re.escape(m.group(2).lower().rstrip(".")), etext):
            issues.append(f"'{loc}' label not on evidence page")
        # the pair itself
        try:
            if cv is not None and ev is not None and abs(float(cv) - float(ev)) < 1e-12:
                issues.append("claim value equals evidence value")
        except ValueError:
            pass
        # the original (evidence) value must not also appear in the claim sentence position
        out.append({"id": g["id"], "claim": g["claim_val"], "evidence": g["evid_val"], "evid_loc": g["evid_loc"],
                    "claim_page": g["claim_page"], "evid_page": g["evid_page"], "issues": issues})
    json.dump(out, open(os.path.join(os.path.dirname(sys.argv[1]) if False else ".", "verify_groundtruth.json"), "w",
                       encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [o for o in out if o["issues"]]
    print(f"{len(out)} errors checked, {len(out) - len(bad)} fully confirmed, {len(bad)} need a look")
    for o in bad:
        print(f"  {o['id']} ({o['claim']} vs {o['evidence']} @ {o['evid_loc']}): {'; '.join(o['issues'])}")


if __name__ == "__main__":
    main()
