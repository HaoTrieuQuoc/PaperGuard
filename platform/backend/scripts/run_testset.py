"""End-to-end test on the 40 synthetic test PDFs: runs the real pipeline (parse → LayoutNet → PaperIR → Format →
offline References) on every PDF and checks each expected finding of the ground truth.

    python platform/backend/scripts/run_testset.py                      # → docs/platform/testset_report.md
    python platform/backend/scripts/run_testset.py --only 13 30          # a few cases, printed only

Ground truth: docs/project/PaperGuard_40_Test_Cases.md (case → rule, report area, page).
A case passes when every expected finding is reported in the expected area (and on the expected page when the
rule points at one). Required rules that fail without being expected are listed as possible false alarms.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT / "src"))

from paperguard.config import load_settings  # noqa: E402
from paperguard.format_engine.core import load_template  # noqa: E402
from paperguard.layout.engine import LayoutEngine  # noqa: E402
from paperguard.pipeline import run_pipeline  # noqa: E402

CASE_RE = re.compile(r"^### \d+\. Case (\d+) — `([^`]+)`")
FIND_RE = re.compile(r"\*\*Finding(?: \d+)?:\*\* `([^`]+)`")
WHERE_RE = re.compile(r"Dự kiến xuất hiện ở:\*\* `([^`]+)` → \*\*([^*]+)\*\*;.*?\*\*trang (\d+)\*\*")
REF_RULES = {"F-REF-06", "F-REF-08", "N-REF-09", "N-REF-10"}


def ground_truth(md: Path) -> dict:
    cases, cur, rule = {}, None, None
    for line in md.read_text(encoding="utf-8").splitlines():
        if m := CASE_RE.match(line):
            cur = cases.setdefault(m.group(1), {"file": m.group(2), "expect": []})
        elif cur is not None and (m := FIND_RE.search(line)):
            rule = m.group(1)
        elif cur is not None and rule and (m := WHERE_RE.search(line)):
            cur["expect"].append({"rule": rule, "module": m.group(1), "area": m.group(2), "page": int(m.group(3))})
            rule = None
    return cases


def check(exp: dict, res: dict) -> tuple[bool, str]:
    fmt, refs, rule = res["format"], res["references"], exp["rule"]
    if exp["module"] == "Consistency":
        return False, "chưa có module Consistency"
    if exp["area"] == "Từ chối cả bài":
        rej = fmt.get("rejected")
        return bool(rej and rej["rule_id"] == rule), (rej or {}).get("message", "không bị từ chối")
    if rule in REF_RULES:
        if not refs:
            return False, "không có kết quả References"
        if rule == "N-REF-10":
            u = refs["citations"]["unresolved"]
            return bool(u), f"trích dẫn không có trong danh mục: {u}"
        if rule == "N-REF-09":
            u = refs["citations"]["uncited"]
            return bool(u), f"không được trích dẫn: {u}"
        kinds = {"F-REF-06": ("duplicate",), "F-REF-08": ("doi_format", "doi_invalid")}[rule]
        hit = [e["number"] for e in refs["entries"] if any(f["kind"] in kinds for f in e["flags"])]
        return bool(hit), f"tài liệu bị gắn cờ: {hit}"
    r = next((r for r in fmt["rules"] if r["rule_id"] == rule), None)
    if not r:
        return False, "rule không tồn tại"
    fs = [f for f in fmt["findings"] if f["rule_id"] == rule]
    if r["status"] != "fail":
        return False, f"status {r['status']}" + (f" ({r['reason']})" if r.get("reason") else "") + \
            (f", đo được: {r['measured']}" if r.get("measured") else "")
    area = "Cần sửa" if r["tier"] == "core" else "Gợi ý thêm"
    pages = sorted({e["page"] for f in fs for e in f["evidence"] if e.get("page")})
    msg = f"{area}, trang {pages}: {fs[0]['message']}"
    if area != exp["area"]:
        return False, f"sai khu vực (mong đợi {exp['area']}): {msg}"
    if exp["page"] not in pages:
        return False, f"sai trang (mong đợi {exp['page']}): {msg}"
    return True, msg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf_dir", default=str(REPO / "research/datasets/Test_Dataset"))
    ap.add_argument("--truth", default=str(REPO / "docs/project/PaperGuard_40_Test_Cases.md"))
    ap.add_argument("--out", default=str(REPO / "docs/platform/testset_report.md"))
    ap.add_argument("--json", default=None, help="also dump every result (format + references) to this file")
    ap.add_argument("--only", nargs="*", help="case ids, e.g. 13 30")
    args = ap.parse_args()

    cases = ground_truth(Path(args.truth))
    if args.only:
        cases = {k: v for k, v in cases.items() if k in {c.zfill(2) for c in args.only}}
    cfg = load_settings()
    tok = Path(cfg["layout"]["checkpoint"]) / "tokenizer.json"
    if tok.exists():
        from paperguard.references import ligatures
        ligatures.load_vocabulary(str(tok))
    lay = cfg["layout"]
    eng = LayoutEngine(lay["checkpoint"], device=lay["device"], fp16=lay["fp16"], batch_size=lay["batch_size"])
    tpl = load_template(Path(cfg["templates_dir"]) / f"{cfg['default_template']}.yaml")   # standard mode, as in the app

    rows, n_ok, n_exp, dump = [], 0, 0, {}
    with ProcessPoolExecutor(cfg["parsing"]["workers"]) as pool:
        for cid, case in cases.items():
            res = run_pipeline(Path(args.pdf_dir) / case["file"], eng, tpl, pool)
            dump[cid] = {"format": {k: res["format"][k] for k in ("rejected", "rules", "findings")},
                         "references": res["references"]}
            expected = {e["rule"] for e in case["expect"]}
            checks = []
            for e in case["expect"]:
                ok, why = check(e, res)
                n_exp += e["module"] != "Consistency"
                n_ok += ok and e["module"] != "Consistency"
                checks.append((e, ok, why))
            extra = [] if res["format"].get("rejected") else \
                [f"{r['rule_id']}: {next(f['message'] for f in res['format']['findings'] if f['rule_id'] == r['rule_id'])}"
                 for r in res["format"]["rules"]
                 if r["status"] == "fail" and r["tier"] == "core" and r["rule_id"] not in expected]
            rows.append((cid, case, checks, extra))
            mark = "OK " if all(c[1] for c in checks if c[0]["module"] != "Consistency") else "MISS"
            print(f"[{mark}] {cid} {case['file']}" + "".join(f"\n      {c[0]['rule']}: {c[2]}" for c in checks)
                  + "".join(f"\n      + {x}" for x in extra), flush=True)

    print(f"\n{n_ok}/{n_exp} lỗi mong đợi được phát hiện đúng.")
    if args.json:
        Path(args.json).write_text(json.dumps(dump, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.only:
        return
    lines = ["# Kết quả kiểm thử end-to-end trên 40 PDF test", "",
             "Sinh bởi `platform/backend/scripts/run_testset.py`. Mỗi PDF chạy qua đúng pipeline của app "
             "(đọc PDF → PGLayoutNet → PaperIR → Format, chế độ tiêu chuẩn → References offline). Ground truth: "
             "`docs/project/PaperGuard_40_Test_Cases.md`.", "",
             f"**{n_ok}/{n_exp}** lỗi mong đợi (Format + References) được phát hiện đúng khu vực và đúng trang. "
             "Lỗi Consistency (case 31) chưa tính vì module chưa có.", "",
             "| Case | File | Lỗi mong đợi | Kết quả | Chi tiết | Lỗi bắt buộc khác (có thể báo nhầm) |",
             "|---|---|---|---|---|---|"]
    for cid, case, checks, extra in rows:
        exp = "<br>".join(f"`{c[0]['rule']}` ({c[0]['area']})" for c in checks) or "đối chứng"
        res = "<br>".join("—" if c[0]["module"] == "Consistency" else ("✅" if c[1] else "❌") for c in checks) or \
            ("✅" if not extra else "⚠️")
        why = "<br>".join(c[2].replace("|", "/") for c in checks)
        lines.append(f"| {cid} | `{case['file']}` | {exp} | {res} | {why} | {'<br>'.join(x.replace('|', '/') for x in extra)} |")
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", args.out)


if __name__ == "__main__":
    main()
