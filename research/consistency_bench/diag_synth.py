"""Why are synthetic errors missed? For each case, on the CLEAN paper: is the sentence value linked to its table
cell (supported), linked to another cell, or not linked; and which anchor skip reasons fired for that sentence."""
import collections, contextlib, io, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_synth as M
from paperguard.consistency import anchor
runs, ir_dir, pdf_dir = sys.argv[1:4]
out = collections.Counter(); rows = []
for p in sorted(Path(runs).glob("*.json")):
    r = json.load(open(p, encoding="utf-8"))
    if "gt" not in r:
        continue
    g = r["gt"]; pid = r["paper_id"]
    ir = json.load(open(Path(ir_dir) / f"{pid}.json", encoding="utf-8"))
    words = M.words_from_pdf(str(Path(pdf_dir) / f"{pid}.pdf"))
    rep = M.run(ir, str(Path(pdf_dir) / f"{pid}.pdf"), words)
    ev = float(g["evid_val"])
    sup = [x for x in rep.get("supported") or [] if x["text"].get("page") == g["claim_page"]
           and M.re.sub(r"[^\d.]", "", str(x["text"].get("value_text"))) == g["evid_val"]]
    rows_named = [rw["name"] for rw in anchor.build_rows(M.CAP["tables"], anchor.own_method_names(M.CAP["sents"]),
                                                         anchor.proper_names(M.CAP["sents"]))
                  if rw["rx"].search(g["sentence"])]
    if sup:
        kind = "linked_to_cell" if any(abs((x["cell"].get("value") or -1) - ev) < 1e-9 for x in sup) else "linked_elsewhere"
    else:
        kind = "not_linked:row_named" if rows_named else "not_linked:no_row_named"
    out[kind] += 1
    rows.append({"pid": pid, "kind": kind, "rows_named": rows_named[:4], "row": g["evid_row"], "col": g["evid_col"],
                 "val": g["evid_val"], "sentence": g["sentence"][:220]})
    print(pid, kind, flush=True)
json.dump(rows, open("diag_synth.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(dict(out))
