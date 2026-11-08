"""Build docs/platform/rubric_format.html: every Format rule with its tier, what it checks, its basis, the template
parameters and the fix guide. Generated from the rule registry and the template, so it always matches the engine.

    python platform/backend/scripts/build_rubric_page.py [--template springer_lncs]
"""
from __future__ import annotations

import argparse
import html
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import yaml  # noqa: E402

import paperguard.format_engine.rules  # noqa: E402,F401  (registers the rules)
from paperguard.format_engine.core import CATEGORIES, RULES  # noqa: E402
from paperguard.format_engine.guides import GUIDES, ISSUES  # noqa: E402
from paperguard.format_engine.guides_plain import PLAIN  # noqa: E402

TIERS = {
    "reject": ("Từ chối cả bài", "Sai rule này thì cả bài bị tính là sai mẫu, không kiểm tra tiếp phần nào."),
    "core": ("Bắt buộc", "Lỗi phải sửa, hiện ở mục “Cần sửa”."),
    "tip": ("Gợi ý", "Không tính là lỗi bắt buộc, hiện ở mục “Gợi ý thêm”."),
    "elsewhere": ("Module References", "Đã kiểm tra ở tab References, Format không báo lại để một lỗi không bị đếm hai lần."),
    "off": ("Tắt", "Không chạy ở chế độ tiêu chuẩn (chế độ nghiêm ngặt vẫn chạy)."),
}
OWNED_TITLES = {"N-REF-09": "tài liệu không được trích dẫn", "N-REF-10": "trích dẫn không có trong danh mục"}
SEVERITY = {"error": "Lỗi", "warning": "Cảnh báo", "info": "Thông tin"}
PARAM_NAMES = {
    "tolerance_pt": "dung sai (pt)", "size_pt": "cỡ chữ (pt)", "max_words": "tối đa (từ)", "min_words": "tối thiểu (từ)",
    "max_chars": "tối đa (ký tự)", "min_pages": "áp dụng từ (trang)", "max_pages": "số trang tối đa",
    "exclude_references": "không tính trang References", "width_mm": "chiều rộng (mm)", "height_mm": "chiều cao (mm)",
    "tolerance_frac": "dung sai (tỉ lệ)", "min_keywords": "từ khoá tối thiểu", "max_keywords": "từ khoá tối đa",
    "severity": "mức báo", "enabled": "bật", "allowed": "cho phép", "ambiguity_ratio": "ngưỡng mơ hồ",
    "report_when_none": "báo cả khi không có hình/bảng", "min_area_frac": "diện tích vùng tối thiểu (tỉ lệ trang)",
    "level1_pt": "cấp 1 (pt)", "level2_pt": "cấp 2 (pt)", "min_main_share": "tỉ lệ font chính tối thiểu",
    "max_sans_share": "tỉ lệ font không chân tối đa", "min_pt": "cỡ tối thiểu (pt)", "expected_style": "kiểu mong đợi",
    "min_share": "tỉ lệ tối thiểu", "allowed_sizes": "khổ giấy hợp lệ (pt)", "required": "mục bắt buộc",
}


def esc(x) -> str:
    return html.escape(str(x), quote=True)


def tier_of(rid: str, t: dict) -> str:
    if rid in (t.get("reject_on") or []):
        return "reject"
    if rid in (t.get("core") or []):
        return "core"
    if rid in (t.get("elsewhere") or {}):
        return "elsewhere"
    if rid in (t.get("disabled") or []):
        return "off"
    return "tip"


def fmt_value(v) -> str:
    if isinstance(v, bool):
        return "có" if v else "không"
    if v is None:
        return "không đặt (không kiểm tra)"
    if isinstance(v, dict):
        return "; ".join(f"{k}: {' × '.join(map(str, x)) if isinstance(x, list) else x}" for k, x in v.items())
    if isinstance(v, list):
        if v and isinstance(v[0], dict):
            return "; ".join(f"{d.get('section')} ({SEVERITY.get(d.get('severity'), d.get('severity'))})" for d in v)
        return ", ".join(map(str, v))
    return SEVERITY.get(v, str(v)) if isinstance(v, str) else str(v)


def params_html(p: dict) -> str:
    if not p:
        return ""
    rows = "".join(f"<tr><th>{esc(PARAM_NAMES.get(k, k))}</th><td>{esc(fmt_value(v))}</td></tr>" for k, v in p.items())
    return f'<div class="blk"><h4>Tham số trong template</h4><table class="params">{rows}</table></div>'


def guide_html(rid: str) -> str:
    g = PLAIN.get(rid) or GUIDES.get(rid) or {}
    out = []
    if g.get("why"):
        out.append(f'<div class="blk"><h4>Vì sao</h4><p>{esc(g["why"])}</p></div>')
    if g.get("fix"):
        out.append('<div class="blk"><h4>Cách sửa</h4><ol>' + "".join(f"<li>{esc(s)}</li>" for s in g["fix"]) + "</ol></div>")
    if g.get("latex"):
        out.append(f'<div class="blk"><h4>LaTeX</h4><pre>{esc(g["latex"])}</pre></div>')
    if g.get("word"):
        out.append(f'<div class="blk"><h4>Word</h4><p>{esc(g["word"])}</p></div>')
    return "".join(out)


def build(template: str) -> str:
    t = yaml.safe_load((ROOT / "configs" / "templates" / f"{template}.yaml").read_text(encoding="utf-8"))
    params = t.get("rules") or {}
    elsewhere = t.get("elsewhere") or {}
    rules = []
    for rid, r in RULES.items():
        tier = tier_of(rid, t)
        p = dict(params.get(rid) or {})
        sev = p.get("severity", r.severity)
        rules.append({"id": rid, "cat": r.category, "tier": tier, "title": r.title, "desc": r.description,
                      "ref": r.reference, "sev": sev, "issue": ISSUES.get(rid, ""), "params": p,
                      "owner": elsewhere.get(rid, "")})
    counts = {k: sum(1 for r in rules if r["tier"] == k) for k in TIERS}
    counts["core"] += counts["reject"]           # the reject rule is also a required rule
    owned_only = [k for k in elsewhere if k not in RULES]     # checks that exist only in the References module
    counts["elsewhere"] += len(owned_only)
    extra = {"core": f" Gồm cả {', '.join(t.get('reject_on') or [])}.",
             "elsewhere": " Gồm " + ", ".join(k for k in elsewhere if k in RULES) + " và các kiểm tra riêng của References: "
                          + "; ".join(f"{k} {OWNED_TITLES.get(k, '')}".strip() for k in owned_only) + "." if owned_only else ""}

    # ---------------------------------------------------------------- summary table (one row per rule)
    sum_rows = []
    for c, cname in CATEGORIES.items():
        rs = [r for r in rules if r["cat"] == c]
        if not rs:
            continue
        sum_rows.append(f'<tr class="cat-row"><th colspan="4">{esc(cname)} · {len(rs)} rule</th></tr>')
        for r in rs:
            label = TIERS[r["tier"]][0]
            sum_rows.append(f'<tr data-tier="{r["tier"]}"><td class="mono"><a href="#{r["id"]}">{r["id"]}</a></td>'
                            f'<td>{esc(r["title"])}</td><td><span class="tag t-{r["tier"]}">{label}</span></td>'
                            f'<td>{esc(SEVERITY.get(r["sev"], r["sev"]))}</td></tr>')

    # ---------------------------------------------------------------- detail cards
    cards = []
    for c, cname in CATEGORIES.items():
        rs = [r for r in rules if r["cat"] == c]
        if not rs:
            continue
        cards.append(f'<h3 class="cat-head" data-cat="{c}">{esc(cname)}</h3>')
        for r in rs:
            label = TIERS[r["tier"]][0]
            note = ""
            if r["tier"] == "reject":
                note = '<p class="note bad">Rule loại bài: chạy đầu tiên. Nếu sai, mọi rule khác ghi “Không kiểm tra: bài không đúng mẫu LNCS” và References không được tra cứu.</p>'
            elif r["tier"] == "elsewhere":
                note = f'<p class="note">Đã kiểm tra ở module <b>{esc(r["owner"])}</b>.</p>'
            elif r["id"] == "F-PAGE-07":
                note = '<p class="note">Tự bật thành rule bắt buộc khi giảng viên nhập giới hạn số trang lúc tải bài.</p>'
            elif r["id"] == "F-FRONT-04":
                note = '<p class="note">Tự tắt khi tải bài ở chế độ ẩn danh (bản nộp double-blind).</p>'
            search = " ".join([r["id"], r["title"], r["desc"], r["issue"], cname, label]).lower()
            cards.append(f'''<article class="rule" id="{r["id"]}" data-tier="{r["tier"]}" data-cat="{c}" data-q="{esc(search)}">
  <header><span class="mono rid">{r["id"]}</span><h2>{esc(r["title"])}</h2>
    <span class="tag t-{r["tier"]}">{label}</span><span class="sev s-{esc(r["sev"])}">{esc(SEVERITY.get(r["sev"], r["sev"]))}</span></header>
  {note}
  <div class="grid">
    <div class="blk"><h4>Kiểm tra gì</h4><p>{esc(r["desc"])}</p></div>
    <div class="blk"><h4>Căn cứ</h4><p>{esc(r["ref"])}</p>{f'<h4>Tên lỗi hiển thị</h4><p>“{esc(r["issue"])}”</p>' if r["issue"] else ""}</div>
  </div>
  {params_html(r["params"])}
  <details><summary>Hướng dẫn sửa cho sinh viên</summary>{guide_html(r["id"]) or '<p class="muted">Chưa có hướng dẫn.</p>'}</details>
</article>''')

    tier_cards = "".join(
        f'<div class="tcard t-{k}"><div class="n">{counts[k] if k != "reject" else counts["reject"]}</div>'
        f'<div class="l">{TIERS[k][0]}</div><p>{TIERS[k][1]}{esc(extra.get(k, ""))}</p></div>'
        for k in ("core", "reject", "tip", "elsewhere", "off"))
    chips = '<button class="chip on" data-f="all">Tất cả <b>{}</b></button>'.format(len(rules)) + "".join(
        f'<button class="chip" data-f="{k}">{TIERS[k][0]} <b>{sum(1 for r in rules if r["tier"] == k)}</b></button>'
        for k in ("core", "reject", "tip", "elsewhere", "off"))

    return PAGE.format(
        name=esc(t.get("name", template)), version=esc(t.get("version", "")), total=len(rules),
        date=time.strftime("%d/%m/%Y"), tier_cards=tier_cards, chips=chips,
        sum_rows="\n".join(sum_rows), cards="\n".join(cards), template=esc(template),
        data=json.dumps({k: TIERS[k][0] for k in TIERS}, ensure_ascii=False))


PAGE = """<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rubric Format PaperGuard</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500&display=swap">
<style>
:root {{
  --bg:#f6f7f9; --panel:#fff; --ink:#0f172a; --ink2:#334155; --muted:#64748b; --line:#e5e7eb; --soft:#f1f5f9;
  --accent:#4f46e5; --core:#4f46e5; --core-soft:#eef2ff; --reject:#b91c1c; --reject-soft:#fee2e2;
  --tip:#0369a1; --tip-soft:#e0f2fe; --else:#7c3aed; --else-soft:#f3e8ff; --off:#64748b; --off-soft:#f1f5f9;
  --warn:#b45309; --warn-soft:#fef3c7;
}}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{
  --bg:#0b0f17; --panel:#131a24; --ink:#e5e9f0; --ink2:#c4cbd6; --muted:#8b95a5; --line:#243041; --soft:#1a2230;
  --accent:#8b8cff; --core:#8b8cff; --core-soft:#1e2140; --reject:#f87171; --reject-soft:#2a1618;
  --tip:#38bdf8; --tip-soft:#0c2533; --else:#c4b5fd; --else-soft:#231a3a; --off:#8b95a5; --off-soft:#1a2230;
  --warn:#fbbf24; --warn-soft:#2b2010; }} }}
:root[data-theme="dark"] {{
  --bg:#0b0f17; --panel:#131a24; --ink:#e5e9f0; --ink2:#c4cbd6; --muted:#8b95a5; --line:#243041; --soft:#1a2230;
  --accent:#8b8cff; --core:#8b8cff; --core-soft:#1e2140; --reject:#f87171; --reject-soft:#2a1618;
  --tip:#38bdf8; --tip-soft:#0c2533; --else:#c4b5fd; --else-soft:#231a3a; --off:#8b95a5; --off-soft:#1a2230;
  --warn:#fbbf24; --warn-soft:#2b2010; }}
* {{ box-sizing:border-box }}
body {{ margin:0; background:var(--bg); color:var(--ink); font:15px/1.55 Inter, system-ui, sans-serif }}
.wrap {{ max-width:1080px; margin:0 auto; padding:32px 16px 80px }}
h1 {{ font-size:28px; margin:0 0 4px; letter-spacing:-.01em }}
.sub {{ color:var(--muted); margin:0 0 24px }}
.mono {{ font-family:"JetBrains Mono", ui-monospace, monospace; font-size:13px }}
.panel {{ background:var(--panel); border:1px solid var(--line); border-radius:14px; padding:20px; margin-bottom:20px }}
.panel h2 {{ font-size:18px; margin:0 0 12px }}
.tiers {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:12px }}
.tcard {{ border-radius:12px; padding:14px; border:1px solid var(--line); background:var(--soft) }}
.tcard .n {{ font-size:28px; font-weight:700 }}
.tcard .l {{ font-weight:600 }}
.tcard p {{ margin:6px 0 0; font-size:13px; color:var(--ink2) }}
.tcard.t-core .n {{ color:var(--core) }} .tcard.t-reject .n {{ color:var(--reject) }} .tcard.t-tip .n {{ color:var(--tip) }}
.tcard.t-elsewhere .n {{ color:var(--else) }} .tcard.t-off .n {{ color:var(--off) }}
ol.flow {{ margin:0; padding-left:20px }} ol.flow li {{ margin:6px 0 }}
.tag {{ display:inline-block; padding:2px 9px; border-radius:999px; font-size:12px; font-weight:600; white-space:nowrap }}
.t-core.tag {{ background:var(--core-soft); color:var(--core) }} .t-reject.tag {{ background:var(--reject-soft); color:var(--reject) }}
.t-tip.tag {{ background:var(--tip-soft); color:var(--tip) }} .t-elsewhere.tag {{ background:var(--else-soft); color:var(--else) }}
.t-off.tag {{ background:var(--off-soft); color:var(--off) }}
.sev {{ font-size:12px; color:var(--muted); white-space:nowrap }}
.sev.s-error {{ color:var(--reject) }} .sev.s-warning {{ color:var(--warn) }}
table {{ border-collapse:collapse; width:100% }}
.summary {{ overflow-x:auto }}
.summary td, .summary th {{ padding:7px 10px; border-bottom:1px solid var(--line); text-align:left; vertical-align:top }}
.summary tr.cat-row th {{ background:var(--soft); font-size:13px; color:var(--ink2) }}
.summary a {{ color:var(--accent); text-decoration:none }}
.tools {{ position:sticky; top:0; z-index:5; background:var(--bg); padding:12px 0; display:flex; flex-wrap:wrap; gap:8px; align-items:center }}
.tools input {{ flex:1 1 240px; min-width:0; padding:9px 12px; border:1px solid var(--line); border-radius:10px; background:var(--panel); color:var(--ink); font:inherit }}
.chip {{ border:1px solid var(--line); background:var(--panel); color:var(--ink2); border-radius:999px; padding:6px 12px; font:inherit; font-size:13px; cursor:pointer }}
.chip.on {{ background:var(--ink); color:var(--bg); border-color:var(--ink) }}
.cat-head {{ font-size:15px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted); margin:28px 0 10px }}
.rule {{ background:var(--panel); border:1px solid var(--line); border-radius:14px; padding:16px 18px; margin-bottom:12px; scroll-margin-top:70px }}
.rule[data-tier="reject"] {{ border-color:var(--reject) }}
.rule header {{ display:flex; flex-wrap:wrap; align-items:center; gap:8px 10px }}
.rule h2 {{ font-size:16px; margin:0; flex:1 1 260px }}
.rid {{ color:var(--muted) }}
.grid {{ display:grid; grid-template-columns:1fr 1fr; gap:4px 20px }}
@media (max-width:700px) {{ .grid {{ grid-template-columns:1fr }} }}
.blk h4 {{ margin:12px 0 2px; font-size:12px; text-transform:uppercase; letter-spacing:.05em; color:var(--muted) }}
.blk p {{ margin:0; color:var(--ink2) }}
.blk ol {{ margin:4px 0 0; padding-left:20px; color:var(--ink2) }}
.params {{ font-size:13px; max-width:560px }}
.params th, .params td {{ text-align:left; padding:4px 10px 4px 0; border-bottom:1px dashed var(--line); font-weight:400 }}
.params th {{ color:var(--muted); width:45% }}
pre {{ background:var(--soft); border-radius:8px; padding:10px; overflow-x:auto; font-size:12.5px; margin:4px 0 0 }}
details {{ margin-top:12px }}
summary {{ cursor:pointer; color:var(--accent); font-weight:500; font-size:14px }}
.note {{ margin:10px 0 0; padding:8px 12px; border-radius:8px; background:var(--soft); font-size:13.5px; color:var(--ink2) }}
.note.bad {{ background:var(--reject-soft); color:var(--reject) }}
.muted {{ color:var(--muted) }}
.empty {{ display:none; color:var(--muted); padding:20px; text-align:center }}
footer {{ color:var(--muted); font-size:13px; margin-top:32px }}
@media print {{ .tools {{ display:none }} details {{ display:block }} details > * {{ display:block }} .rule {{ break-inside:avoid }} }}
</style>
</head>
<body>
<div class="wrap">
  <h1>Rubric kiểm tra định dạng</h1>
  <p class="sub">PaperGuard · mẫu {name} (template <span class="mono">{template}</span>, phiên bản {version}) · {total} rule · tạo ngày {date}.
    PaperGuard không chấm điểm: rubric này cho biết bài sai ở đâu và cần sửa gì.</p>

  <section class="panel">
    <h2>Các mức của rule</h2>
    <div class="tiers">{tier_cards}</div>
  </section>

  <section class="panel">
    <h2>Luật áp dụng khi kiểm tra một bài</h2>
    <ol class="flow">
      <li><b>Loại bài trước.</b> Rule “Từ chối cả bài” (F-PAGE-03, bố cục một cột) chạy đầu tiên. Bài dàn hai cột trên ít nhất 2 trang
        (kiểu IEEE/ACM) bị tính là sai mẫu cả bài: các rule khác ghi “Không kiểm tra”, References không được tra cứu.</li>
      <li><b>Bắt buộc.</b> Lỗi của các rule bắt buộc hiện ở mục “Cần sửa”, kèm vùng khoanh trên trang PDF và hướng dẫn sửa.</li>
      <li><b>Gợi ý.</b> Rule gợi ý vẫn chạy, kết quả hiện ở “Gợi ý thêm” và không tính là lỗi bắt buộc.
        Một rule bắt buộc chỉ có phát hiện mức “Thông tin” cũng được chuyển xuống thành gợi ý.</li>
      <li><b>Không báo trùng.</b> Rule thuộc module References (trùng tài liệu, DOI, tài liệu không được trích dẫn,
        trích dẫn không có trong danh mục) chỉ hiện ở tab References.</li>
      <li><b>Tuỳ chọn khi tải bài.</b> Nhập giới hạn số trang thì F-PAGE-07 thành rule bắt buộc. Tải ở chế độ ẩn danh thì F-FRONT-04
        (khối tác giả) được tắt. Chế độ nghiêm ngặt chạy cả các rule đang tắt.</li>
      <li><b>Đánh số liên tục.</b> Đề mục, hình, bảng, công thức và tài liệu phải đánh số từ 1 tăng dần từ trên xuống. Mỗi số được so với số
        đứng ngay trước nó, nên một số sai chỉ báo một lỗi (ví dụ “Sau 2 là 4: thiếu 3”), không kéo theo các số sau.</li>
      <li><b>Mức báo.</b> Mỗi phát hiện có mức Lỗi, Cảnh báo hoặc Thông tin. Bảng dưới ghi mức mặc định của từng rule.</li>
    </ol>
  </section>

  <section class="panel summary">
    <h2>Bảng tổng hợp {total} rule</h2>
    <table><thead><tr><th>Mã</th><th>Rule</th><th>Mức</th><th>Mức báo</th></tr></thead>
    <tbody>{sum_rows}</tbody></table>
  </section>

  <h2 style="font-size:20px;margin:32px 0 0">Chi tiết từng rule</h2>
  <div class="tools">
    <input id="q" type="search" placeholder="Tìm theo mã, tên rule, nội dung…" aria-label="Tìm rule">
    {chips}
  </div>
  <div id="rules">{cards}</div>
  <p class="empty" id="empty">Không có rule nào khớp.</p>
  <footer>Sinh tự động bởi <span class="mono">scripts/build_rubric_page.py</span> từ bộ rule của engine và
    <span class="mono">configs/templates/{template}.yaml</span>. Sửa mức của một rule trong file template rồi chạy lại script để cập nhật trang này.</footer>
</div>
<script>
const TIERS = {data};
const q = document.getElementById('q'), chips = [...document.querySelectorAll('.chip')];
let tier = 'all';
function apply() {{
  const s = q.value.trim().toLowerCase();
  let shown = 0;
  document.querySelectorAll('.rule').forEach(el => {{
    const ok = (tier === 'all' || el.dataset.tier === tier) && (!s || el.dataset.q.includes(s));
    el.style.display = ok ? '' : 'none';
    if (ok) shown++;
  }});
  document.querySelectorAll('.cat-head').forEach(h => {{
    const any = [...document.querySelectorAll('.rule[data-cat="' + h.dataset.cat + '"]')].some(r => r.style.display !== 'none');
    h.style.display = any ? '' : 'none';
  }});
  document.getElementById('empty').style.display = shown ? 'none' : 'block';
}}
q.addEventListener('input', apply);
chips.forEach(c => c.addEventListener('click', () => {{
  chips.forEach(x => x.classList.toggle('on', x === c)); tier = c.dataset.f; apply();
}}));
</script>
</body>
</html>
"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", default="springer_lncs")
    ap.add_argument("--out", default=str(ROOT.parents[1] / "docs" / "platform" / "rubric_format.html"))
    a = ap.parse_args()
    Path(a.out).write_text(build(a.template), encoding="utf-8")
    print("wrote", a.out)
