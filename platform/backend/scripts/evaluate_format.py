"""Run Check Format over a set of published LNCS papers and report, per rule, how often it fires.

Published papers went through Springer's production, so a rule that fails on many of them is either a real,
common deviation (worth knowing) or a false positive (worth fixing). Also reports latency per stage.

    python platform/backend/scripts/evaluate_format.py --split test   # -> docs/platform/format_eval.md
"""
import argparse
import collections
import gzip
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT / "src"))

from paperguard.config import load_settings  # noqa: E402
from paperguard.format_engine.core import RULES, load_template  # noqa: E402
from paperguard.layout.engine import LayoutEngine  # noqa: E402
from paperguard.pipeline import run_pipeline  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test", help="papers of this LayoutNet split (never used for training)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--pdf_dir", default=str(REPO / "research/datasets/LNCS_Springer"))
    ap.add_argument("--out", default=str(REPO / "docs/platform/format_eval.md"))
    ap.add_argument("--standard", action="store_true", help="run the standard mode (default: strict, every rule runs)")
    ap.add_argument("--dump", default="", help="also write every finding as JSON lines to this file")
    args = ap.parse_args()

    data = REPO / "research/layoutnet/outputs/data_v2" / f"{args.split}.jsonl.gz"
    with gzip.open(data, "rt", encoding="utf-8") as f:
        papers = sorted({json.loads(line)["paper"] for line in f})
    if args.limit:
        papers = papers[:args.limit]
    cfg = load_settings()
    tok = Path(cfg["layout"]["checkpoint"]) / "tokenizer.json"    # the server repairs lost ligatures the same way
    if tok.exists():
        from paperguard.references import ligatures
        ligatures.load_vocabulary(str(tok))
    lay = cfg["layout"]
    eng = LayoutEngine(lay["checkpoint"], device=lay["device"], fp16=lay["fp16"], batch_size=lay["batch_size"])
    tpl = load_template(Path(cfg["templates_dir"]) / f"{cfg['default_template']}.yaml")
    if not args.standard:
        tpl["mode"] = "strict"
    dump = open(args.dump, "w", encoding="utf-8") if args.dump else None

    status = collections.defaultdict(collections.Counter)
    sev_by_rule = collections.defaultdict(collections.Counter)
    examples = collections.defaultdict(list)
    times, scores = [], []
    with ProcessPoolExecutor(cfg["parsing"]["workers"]) as pool:
        run_pipeline(Path(args.pdf_dir) / f"{papers[0]}.pdf", eng, tpl, pool)        # warm-up, not timed
        t0 = time.time()
        for i, p in enumerate(papers, 1):
            res = run_pipeline(Path(args.pdf_dir) / f"{p}.pdf", eng, tpl, pool)
            t = res["timings"]
            times.append(t)
            scores.append(res["format"]["score"])
            for r in res["format"]["rules"]:
                status[r["rule_id"]][r["status"]] += 1
            for f in res["format"]["findings"]:
                if dump:
                    dump.write(json.dumps({"paper": p, "rule": f["rule_id"], "message": f["message"]}, ensure_ascii=False) + "\n")
                sev_by_rule[f["rule_id"]][f["severity"]] += 1
                if len(examples[f["rule_id"]]) < 3:
                    examples[f["rule_id"]].append(f"{p}: {f['message']}")
            print(f"[{i}/{len(papers)}] {p} {t['pages']} p {t['total_ms']:.0f} ms score {res['format']['score']}", flush=True)
        wall = time.time() - t0

    pages = sum(t["pages"] for t in times)
    avg = lambda k: sum(t[k] for t in times) / pages
    lines = [
        f"# Check Format: đánh giá trên {len(papers)} bài LNCS đã xuất bản (split `{args.split}`)",
        "",
        f"Sinh bởi `scripts/evaluate_format.py` ngày {time.strftime('%Y-%m-%d')}. Engine: "
        f"{eng.info['device_name']}, fp16={eng.info['fp16']}, fast_attention={eng.info['fast_attention']}.",
        "",
        "## Tốc độ",
        "",
        "| Chỉ số | Giá trị |",
        "|---|---|",
        f"| Số bài · số trang | {len(papers)} · {pages} |",
        f"| Thời gian trung bình / bài | {sum(t['total_ms'] for t in times) / len(times) / 1000:.2f} s |",
        f"| Thời gian trung bình / trang | {avg('total_ms'):.0f} ms |",
        f"| Đọc PDF / trang | {avg('parse_ms'):.0f} ms |",
        f"| LayoutNet v2 / trang | {avg('layout_ms'):.0f} ms |",
        f"| Dựng PaperIR / trang | {avg('structure_ms'):.0f} ms |",
        f"| Chạy {len(RULES)} rule / trang | {avg('format_ms'):.1f} ms |",
        f"| Thông lượng | {pages / wall:.1f} trang/s |",
        "",
        f"Điểm tuân thủ trung bình: **{sum(scores) / len(scores):.1f}** (thấp nhất {min(scores):.1f}, cao nhất {max(scores):.1f}).",
        "",
        "## Tỉ lệ rule báo lỗi trên bài đã xuất bản",
        "",
        "Cột *báo lỗi* = số bài mà rule có ít nhất một phát hiện. Rule báo lỗi trên nhiều bài đã qua khâu xuất bản cần "
        "xem lại: hoặc là sai lệch phổ biến có thật, hoặc là báo sai.",
        "",
        "| Rule | Tên | Mức | Đạt | Báo lỗi | Không áp dụng | Phát hiện (lỗi/cảnh báo/gợi ý) |",
        "|---|---|---|---|---|---|---|",
    ]
    for rid, spec in RULES.items():
        c, s = status[rid], sev_by_rule[rid]
        lines.append(f"| {rid} | {spec.title} | {spec.severity} | {c['pass']} | {c['fail']} | {c['not_applicable']} | "
                     f"{s['error']}/{s['warning']}/{s['info']} |")
    lines += ["", "## Ví dụ phát hiện", ""]
    for rid in RULES:
        if examples[rid]:
            lines.append(f"**{rid}**")
            lines += [f"- {e}" for e in examples[rid]]
            lines.append("")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print("->", out)


if __name__ == "__main__":
    main()
