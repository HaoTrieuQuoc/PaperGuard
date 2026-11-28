"""Benchmark the full app on the v2 test cases (TC081+): harder Format errors, Consistency errors, clean controls.

    python platform/backend/scripts/run_testset_v2.py      # -> docs/platform/testset_v2_report.md

Each PDF runs through the same pipeline as the app (parse -> PGLayoutNet -> PaperIR -> Format standard mode ->
Consistency Model 2 + Model 3 -> References offline). Ground truth: research/datasets/Test_Dataset/ground_truth_v2.json
(written by make_testset_v2.py).

Format: an expected rule counts when it fails in the expected area (Cần sửa = scored, Gợi ý thêm = suggestion) and,
when the case names a page, on that page. Consistency: an injected error counts when a finding on that page holds the
injected value (or metric) as one of its two fields. Every other Consistency finding is a false alarm, and so is
every scored Format failure that the case did not expect.
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT / "src"))

from paperguard.config import load_settings  # noqa: E402
from paperguard.format_engine.core import load_template  # noqa: E402
from paperguard.layout.engine import LayoutEngine  # noqa: E402
from paperguard.pipeline import run_pipeline  # noqa: E402

DATA = REPO / "research/datasets/Test_Dataset"


def check_format(exp, fmt):
    r = next((r for r in fmt["rules"] if r["rule_id"] == exp["rule"]), None)
    if fmt.get("rejected"):
        return False, f"bài bị từ chối: {fmt['rejected']['message']}"
    if not r:
        return False, "rule không tồn tại"
    if r["status"] != "fail":
        return False, f"{r['status']}" + (f", đo được {r['measured']}" if r.get("measured") else "")
    fs = [f for f in fmt["findings"] if f["rule_id"] == exp["rule"]]
    area = "Cần sửa" if r["tier"] == "core" else "Gợi ý thêm"
    pages = sorted({e["page"] for f in fs for e in f["evidence"] if e.get("page")})
    msg = f"{area}, trang {pages}: {fs[0]['message'][:90]}"
    if area != exp["area"]:
        return False, f"sai khu vực ({msg})"
    if exp["page"] and exp["page"] not in pages:
        return False, f"sai trang, mong đợi {exp['page']} ({msg})"
    return True, msg


def match_consistency(exp, findings):
    for k, f in enumerate(findings):
        if f["page"] == exp["page"] and any(exp["new"] in (f.get(x) or "") for x in ("a", "b")):
            return k
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--truth", default=str(DATA / "ground_truth_v2.json"))
    ap.add_argument("--out", default=str(REPO / "docs/platform/testset_v2_report.md"))
    ap.add_argument("--json", default=str(ROOT / "data/testset_v2_results.json"))
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()

    cases = json.loads(Path(args.truth).read_text(encoding="utf-8"))
    if args.only:
        cases = [c for c in cases if c["id"] in args.only]
    cfg = load_settings()
    tok = Path(cfg["layout"]["checkpoint"]) / "tokenizer.json"
    if tok.exists():
        from paperguard.references import ligatures
        ligatures.load_vocabulary(str(tok))
    lay = cfg["layout"]
    eng = LayoutEngine(lay["checkpoint"], device=lay["device"], fp16=lay["fp16"], batch_size=lay["batch_size"])
    tpl = load_template(Path(cfg["templates_dir"]) / f"{cfg['default_template']}.yaml")

    rows, dump = [], {}
    fmt_hit, fmt_n = Counter(), Counter()
    con_hit, con_n = Counter(), Counter()
    con_fp = {"consistency": 0, "clean": 0, "format": 0}
    con_total = {"consistency": 0, "clean": 0, "format": 0}
    fmt_extra = {"consistency": 0, "clean": 0, "format": 0}
    n_kind = Counter(c["kind"] for c in cases)
    with ProcessPoolExecutor(cfg["parsing"]["workers"]) as pool:
        for c in cases:
            res = run_pipeline(DATA / c["file"], eng, tpl, pool, consistency_cfg=cfg.get("consistency"))
            fmt, cons = res["format"], res["consistency"] or {"findings": [], "available": False}
            findings = cons.get("findings") or []
            checks, matched = [], set()
            for e in c["expect"]:
                if e["module"] == "Format":
                    ok, why = check_format(e, fmt)
                    fmt_n[e["rule"]] += 1
                    fmt_hit[e["rule"]] += ok
                else:
                    k = match_consistency(e, findings)
                    ok = k is not None
                    if ok:
                        matched.add(k)
                        f = findings[k]
                        why = f"{f['label']} {f['type']}: {f['a']} ↔ {f['b']}"
                    else:
                        why = "không có phát hiện chứa “" + e["new"] + "” ở trang " + str(e["page"])
                    con_n[e["type"]] += 1
                    con_hit[e["type"]] += ok
                checks.append((e, ok, why))
            expected_rules = {e["rule"] for e in c["expect"] if e["module"] == "Format"}
            extra_fmt = [f"{r['rule_id']}" for r in fmt["rules"]
                         if r["status"] == "fail" and r["tier"] == "core" and r["rule_id"] not in expected_rules]
            extra_con = [f for k, f in enumerate(findings) if k not in matched]
            con_fp[c["kind"]] += len(extra_con)
            con_total[c["kind"]] += len(findings)
            fmt_extra[c["kind"]] += len(extra_fmt)
            dump[c["id"]] = {"format": {k: fmt[k] for k in ("rejected", "rules", "findings")}, "consistency": cons}
            rows.append((c, checks, extra_fmt, extra_con))
            mark = "OK  " if all(x[1] for x in checks) else "MISS"
            print(f"[{mark}] {c['id']} {c['kind']:<11} " + " | ".join(
                f"{(e.get('rule') or e.get('type'))}: {'✓' if ok else '✗'} {why[:80]}" for e, ok, why in checks)
                + (f" | +format {extra_fmt}" if extra_fmt else "") + (f" | +cons {len(extra_con)}" if extra_con else ""),
                flush=True)

    Path(args.json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.json).write_text(json.dumps(dump, ensure_ascii=False), encoding="utf-8")

    def pct(a, b):
        return f"{a}/{b} ({a / b:.0%})" if b else "—"

    fh, fn = sum(fmt_hit.values()), sum(fmt_n.values())
    ch, cn = sum(con_hit.values()), sum(con_n.values())
    cons_findings = con_total["consistency"]
    tp = cons_findings - con_fp["consistency"]
    L = ["# Benchmark v2: Format khó hơn + Consistency trên PDF thật", "",
         "Sinh bởi `platform/backend/scripts/run_testset_v2.py` trên các ca TC081+ do "
         "`make_testset_v2.py` tạo từ bài LNCS chưa model nào thấy. Pipeline giống hệt app (chế độ tiêu chuẩn). "
         "Ground truth: `research/datasets/Test_Dataset/ground_truth_v2.json`.", "",
         f"Số ca: {n_kind['format']} ca Format, {n_kind['consistency']} ca Consistency, {n_kind['clean']} bài sạch đối chứng.", "",
         "## Tổng kết", "",
         "| Chỉ số | Kết quả |", "|---|---|",
         f"| Format: lỗi mong đợi phát hiện đúng khu vực, đúng trang | {pct(fh, fn)} |",
         f"| Format: lỗi bắt buộc khác bị báo trên bài sạch | {fmt_extra['clean']} lỗi / {n_kind['clean']} bài |",
         f"| Consistency: lỗi cài được phát hiện (recall) | {pct(ch, cn)} |",
         f"| Consistency: phát hiện đúng / tổng phát hiện trên bài có lỗi (precision) | {pct(tp, cons_findings)} |",
         f"| Consistency: báo sai trên bài sạch | {con_total['clean']} phát hiện / {n_kind['clean']} bài "
         f"({con_total['clean'] / max(n_kind['clean'], 1):.2f} mỗi bài) |",
         f"| Consistency: báo sai trên các ca Format (bài không cài lỗi Consistency) | {con_total['format']} phát hiện / "
         f"{n_kind['format']} bài |", "",
         "## Format theo rule", "", "| Rule | Phát hiện |", "|---|---|"]
    L += [f"| `{r}` | {pct(fmt_hit[r], fmt_n[r])} |" for r in sorted(fmt_n)]
    L += ["", "## Consistency theo loại lỗi", "", "| Loại | Phát hiện |", "|---|---|"]
    L += [f"| {t} | {pct(con_hit[t], con_n[t])} |" for t in sorted(con_n)]
    L += ["", "## Từng ca", "", "| Ca | Loại | Lỗi cài | Kết quả | Chi tiết | Báo thêm (Format bắt buộc / Consistency) |",
          "|---|---|---|---|---|---|"]
    for c, checks, extra_fmt, extra_con in rows:
        exp = "<br>".join((f"`{e['rule']}` tr.{e['page'] or '*'}" if e["module"] == "Format"
                           else f"{e['type']} tr.{e['page']}: {e['old']} → {e['new']}") for e, _, _ in checks) or "bài sạch"
        res = "<br>".join("✅" if ok else "❌" for _, ok, _ in checks) or "—"
        why = "<br>".join(w.replace("|", "/") for _, _, w in checks)
        extra = ", ".join(extra_fmt) + (" / " if extra_fmt and extra_con else "") + \
            "; ".join(f"{f['type']} {f['a']}↔{f['b']} (tr.{f['page']})".replace("|", "/") for f in extra_con[:4]) + \
            (f" … +{len(extra_con) - 4}" if len(extra_con) > 4 else "")
        L.append(f"| {c['id']} | {c['kind']} | {exp} | {res} | {why} | {extra} |")
    Path(args.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"\nFormat {pct(fh, fn)} · Consistency recall {pct(ch, cn)} · precision {pct(tp, cons_findings)} · "
          f"clean: {con_total['clean']} cons findings, {fmt_extra['clean']} format errors\nwrote {args.out}")


if __name__ == "__main__":
    main()
