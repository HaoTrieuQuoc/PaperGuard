"""Collect, for every Test_Matcher v2 case that is not a success at baseline 7302f59, everything needed to diagnose it:
sentence(s), the other side, the current result, every anchor trace reason for the case's values, the numbers in the
sentence, and the tables of the paper that hold the other side's value (with their semantic roles).

  python collect_cases.py <testset_dir> <ir_dir> <pdf_dir> <baseline_results.json> <current_results.json> <out.jsonl>
"""
import contextlib
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[2] / "platform" / "backend" / "src"))
import eval_testset as E                                         # noqa: E402
import paperguard.consistency as C                               # noqa: E402
from paperguard.consistency import anchor, tables as T           # noqa: E402
from paperguard.consistency.numbers import find_numbers          # noqa: E402
from paperguard.consistency.table_semantics import annotate      # noqa: E402

SUCCESS = {"caught", "verified"}


def main():
    testset, ir_dir, pdf_dir, base_p, cur_p, out_p = sys.argv[1:7]
    cases = [json.loads(l) for l in open(Path(testset) / "gt.jsonl", encoding="utf-8")]
    base = {r["id"]: r["result"] for r in json.load(open(base_p))}
    cur = {r["id"]: r["result"] for r in json.load(open(cur_p))}
    out = open(out_p, "w", encoding="utf-8")
    orig_bt = C.build_tables
    for c in cases:
        if base[c["id"]] in SUCCESS:
            continue
        got = {}

        def bt(*a, **k):
            got["t"] = orig_bt(*a, **k)
            return got["t"]
        C.build_tables = bt
        anchor.TRACE = []
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                rep = E.run(c, ir_dir, pdf_dir)
        finally:
            C.build_tables = orig_bt
        e = c.get("edit") or {}
        tv = E.num(e["new"]) if e.get("side") == "text" else E.num(c["text"]["value"])
        other = c.get("table") or c.get("other_text")
        ov = E.num(e["new"]) if e.get("side") == "table" else E.num(other["value"])
        sent = c["text"]["sentence"]
        reasons = [w for s, v, w in anchor.TRACE if E.same(E.num(v), tv) and sent[:40] in s]
        o_reasons = []
        if c.get("other_text"):
            o_reasons = [w for s, v, w in anchor.TRACE if E.same(E.num(v), ov) and other["sentence"][:40] in s]
        nums = [m for _, _, m in find_numbers(sent)]
        tabs = []
        for t in got.get("t") or []:
            hit = [x for x in t.cells if E.same(x.value.value, ov)]
            if not hit:
                continue
            rec = annotate(t)
            cols = {ci.col: ci for ci in rec.columns}
            rows = {ri.row: ri for ri in rec.rows}
            tabs.append({"label": t.label, "caption": t.caption[:160], "cells": [
                {"row_label": x.row_label, "col_header": x.col_header, "groups": x.groups, "text": x.text,
                 "col_role": cols[x.col].role, "row_role": rows[x.row].role} for x in hit[:3]]})
        out.write(json.dumps({
            "case_id": c["id"], "paper_id": c["paper_id"], "bucket": c["bucket"], "comparison": c["comparison"],
            "label": c["label"], "edit": e, "sentence": sent, "value": c["text"]["value"],
            "other_value": other.get("value"), "other_sentence": (c.get("other_text") or {}).get("sentence"),
            "gt_fact_other": other.get("fact"), "baseline_result": base[c["id"]], "current_result": cur[c["id"]],
            "trace_reasons": reasons, "other_trace_reasons": o_reasons,
            "n_numbers": len(nums), "n_decimals": sum(1 for n in nums if n.decimals > 0),
            "tables_with_other_value": tabs,
            "findings_touching_value": [f["title"] for f in rep.get("findings") or []
                                        if any(E.same(E.num(x.get("value_text") or x.get("display")), tv)
                                               for x in f["claims"])],
        }, ensure_ascii=False) + "\n")
        print(c["id"], base[c["id"]], cur[c["id"]], reasons[:3], file=sys.stderr)


if __name__ == "__main__":
    main()
