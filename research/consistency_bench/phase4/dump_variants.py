"""For Test_Matcher v2 cases, print the case sentence and every row of the table holding the other side's value whose
label shares a word with that row (the variant siblings), with their label parts, row groups and semantic roles.

  python dump_variants.py <ir_dir> <pdf_dir> TM2-002 [TM2-010 ...]
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[2] / "platform" / "backend" / "src"))
import eval_testset as E                                           # noqa: E402
from paperguard.consistency import tables as T                     # noqa: E402
from paperguard.consistency.document import words_from_pdf         # noqa: E402
from paperguard.consistency.table_semantics import annotate        # noqa: E402

ir_dir, pdf_dir = sys.argv[1:3]
cases = {json.loads(l)["id"]: json.loads(l) for l in open(HERE.parent.parent / "datasets" / "Test_Matcher_v2" / "gt.jsonl",
                                                           encoding="utf-8")}
for cid in sys.argv[3:]:
    c = cases[cid]
    pid = c["paper_id"]
    ir = json.load(open(Path(ir_dir) / f"{pid}.json", encoding="utf-8"))
    pdf = str(Path(pdf_dir) / f"{pid}.pdf")
    other = c.get("table") or c.get("other_text")
    ov = E.num(other["value"])
    print(f"===== {cid} {c['bucket']} | {c['text']['sentence'][:220]}")
    for t in T.build_tables(ir, words_from_pdf(pdf), pdf):
        hit = [x for x in t.cells if E.same(x.value.value, ov)]
        if not hit:
            continue
        rec = annotate(t)
        rows = {r.row: r for r in rec.rows}
        key = set(w.lower() for w in hit[0].row_label.replace("(", " ").replace(")", " ").split() if len(w) > 2)
        print(f"  {t.label}: hit row {hit[0].row} '{hit[0].row_label}' col {hit[0].col_header} grp {hit[0].groups}")
        seen = set()
        for x in t.cells:
            if x.row in seen:
                continue
            words = set(w.lower() for w in x.row_label.replace("(", " ").replace(")", " ").split())
            if key & words or x.groups == hit[0].groups and x.row in range(hit[0].row - 3, hit[0].row + 4):
                seen.add(x.row)
                r = rows[x.row]
                vals = [y.text for y in t.cells if y.row == x.row and y.col == hit[0].col]
                print(f"    r{x.row:<3} {x.row_label[:45]:45s} parts={[p for _, p in x.label_parts][:3]} "
                      f"grp={x.groups} role={r.role} val@col={vals}")
