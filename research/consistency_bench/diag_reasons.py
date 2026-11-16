import collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_synth as M
from paperguard.consistency import anchor
runs, ir_dir, pdf_dir = sys.argv[1:4]
d = {x["pid"]: x for x in json.load(open("diag_synth.json", encoding="utf-8"))}
cnt = collections.Counter(); ex = collections.defaultdict(list)
for p in sorted(Path(runs).glob("*.json")):
    r = json.load(open(p, encoding="utf-8"))
    if "gt" not in r or d[r["paper_id"]]["kind"] != "not_linked:row_named":
        continue
    g = r["gt"]; pid = r["paper_id"]
    anchor.TRACE = []
    ir = json.load(open(Path(ir_dir) / f"{pid}.json", encoding="utf-8"))
    M.run(ir, str(Path(pdf_dir) / f"{pid}.pdf"), M.words_from_pdf(str(Path(pdf_dir) / f"{pid}.pdf")))
    why = [w for t, v, w in anchor.TRACE if g["evid_val"] in v and t.strip()[:60] == g["sentence"].strip()[:60]]
    k = why[0] if why else "no_trace(sentence has no named row in its own pass / other)"
    cnt[k] += 1; ex[k].append((g["evid_val"], d[pid]["rows_named"], g["evid_row"], g["evid_col"], g["sentence"][:170]))
anchor.TRACE = None
print(dict(cnt))
for k, v in ex.items():
    print("\n##", k)
    for e in v[:5]: print("  ", e)
