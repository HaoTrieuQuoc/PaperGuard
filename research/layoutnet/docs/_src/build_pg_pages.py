"""Assemble P1/P2 explainer pages, reusing the CSS of layoutlmv3_explained.html."""
import re, sys
from pathlib import Path

DOCS = Path(r"C:\Capstone_PaperGuard\PaperGuard\research\layoutnet\docs")
SCR = Path(__file__).parent
base = (DOCS / "layoutlmv3_explained.html").read_text(encoding="utf-8")
css = re.search(r"<style>(.*?)</style>", base, re.S).group(1)
extra = """
:root{--new:#16a34a;--new-soft:#dcfce7;--chg:#b45309;--chg-soft:#fef3c7}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--new:#4ade80;--new-soft:#173323;--chg:#fbbf24;--chg-soft:#3a2e12}}
:root[data-theme="dark"]{--new:#4ade80;--new-soft:#173323;--chg:#fbbf24;--chg-soft:#3a2e12}
.pill.n{background:var(--new-soft);color:var(--new)}
.pill.c{background:var(--chg-soft);color:var(--chg)}
.pill.x{background:var(--bad-soft);color:var(--bad)}
pre .add{background:var(--new-soft);display:inline-block;width:100%}
pre .del{background:var(--bad-soft);display:inline-block;width:100%;text-decoration:line-through;opacity:.8}
pre .cm{color:var(--muted)}
.chg-card{border-left:5px solid var(--new);background:var(--panel);border-radius:0 12px 12px 0;padding:14px 18px;margin:16px 0;border-top:1px solid var(--line);border-right:1px solid var(--line);border-bottom:1px solid var(--line)}
.chg-card h4{margin:0 0 6px}
.where{font-size:13px;color:var(--muted)}
.navpages{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}
.navpages a{border:1px solid var(--line);border-radius:999px;padding:3px 12px;text-decoration:none;font-size:14px;background:var(--panel)}
input[type=range]{width:180px;vertical-align:middle}
select{font:inherit;padding:4px 8px;border-radius:6px;border:1px solid var(--line);background:var(--bg);color:var(--ink)}
.count-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:14px 0}
.count{background:var(--panel);border:1px solid var(--line);border-top:5px solid var(--muted);border-radius:12px;padding:14px 16px}
.count b{display:block;font-size:30px;line-height:1.1;color:var(--ink)}
.count span{font-size:13.5px;color:var(--muted)}
.count.new{border-top-color:var(--new)}.count.new b{color:var(--new)}
.count.chg{border-top-color:var(--chg)}.count.chg b{color:var(--chg)}
.count.bad{border-top-color:var(--bad)}.count.bad b{color:var(--bad)}
.count.keep{border-top-color:var(--text)}
.hl-btns{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}
.hl{transition:opacity .25s}
.vecrow{display:flex;flex-wrap:wrap;align-items:center;gap:6px}
.vecrow i{font-style:normal;font-weight:700;color:var(--muted)}
.vec{display:inline-block;padding:6px 10px;border-radius:6px;font-size:13px;font-weight:600;min-width:64px;text-align:center}
.vec.base{background:var(--code);border:1px solid var(--muted)}
.vec.new{background:var(--new-soft);border:2px solid var(--new);color:var(--ink)}
.vec.out{background:var(--ink);color:var(--bg)}
.stack{display:flex;height:30px;border-radius:6px;overflow:hidden;border:1px solid var(--line)}
.stack div{height:100%}
.legend{display:flex;flex-wrap:wrap;gap:6px 18px;margin-top:8px;font-size:13px}
.legend i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.trace{display:flex;flex-direction:column;gap:0;border-left:3px solid var(--line);margin:12px 0 12px 14px}
.tstep{display:flex;gap:14px;align-items:flex-start;padding:10px 0 10px 0;position:relative}
.tstep .tn{flex:0 0 30px;height:30px;margin-left:-17px;border-radius:50%;background:var(--accent);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700}
.tag{display:inline-block;font-size:12px;font-weight:700;border-radius:999px;padding:0 8px}
.tag.new{background:var(--new-soft);color:var(--new)}.tag.chg{background:var(--chg-soft);color:var(--chg)}
.diff{border:1px solid var(--line);border-radius:10px;overflow:hidden;margin:12px 0;background:var(--code)}
.diff .dh{padding:6px 12px;font:600 12.5px Consolas,monospace;background:var(--panel);border-bottom:1px solid var(--line);color:var(--muted)}
.diff .dw{overflow-x:auto}
.diff table{border-collapse:collapse;width:100%;margin:0;font:12.5px/1.6 Consolas,"Cascadia Code",monospace;background:transparent}
.diff table td{border:0;padding:0 8px;white-space:pre;vertical-align:top}
.diff td.ln{color:var(--muted);text-align:right;width:1%;user-select:none;padding:0 8px 0 10px;font-size:11.5px}
.diff td.sg{width:1%;user-select:none;font-weight:700;padding:0 4px}
.diff tr.a{background:var(--new-soft)}.diff tr.a td.sg{color:var(--new)}
.diff tr.d{background:var(--bad-soft)}.diff tr.d td.sg{color:var(--bad)}.diff tr.d td.cd{opacity:.85}
.diff tr.h td{background:var(--panel);color:var(--accent);font-weight:600;padding:4px 10px;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.diff tr.n td{white-space:normal;font:13px/1.5 inherit;font-family:system-ui,sans-serif;background:var(--chg-soft);color:var(--ink);padding:5px 12px}
.diff tr.e td{color:var(--muted);text-align:center;line-height:1.2}
.diff .cmt{color:var(--muted);font-style:italic}
.dossier{border:1px solid var(--line);border-radius:14px;padding:16px 20px 8px;margin:24px 0;background:var(--panel)}
.dossier>header{display:flex;flex-wrap:wrap;align-items:center;gap:10px;border-bottom:1px solid var(--line);padding-bottom:10px}
.dossier>header h3{margin:0;font-size:19px}
.dn{display:inline-flex;flex:0 0 34px;height:34px;border-radius:50%;background:var(--new);color:#fff;align-items:center;justify-content:center;font-weight:800}
.dossier h4{margin:18px 0 6px;font-size:15.5px;color:var(--accent)}
.dossier .tw table,.dossier table.alt{background:var(--bg)}
table.alt tr.pick td{background:var(--new-soft)}
table.alt tr.pick td:first-child{font-weight:700;color:var(--new)}
a.ref{font-size:.78em;vertical-align:super;text-decoration:none;font-weight:700;margin-left:1px}
.paper{border-left:4px solid var(--wpa);background:var(--wpa-soft);padding:10px 14px;border-radius:0 10px 10px 0;margin:12px 0}
.paper .pt{font-weight:700;color:var(--wpa)}
ol.refs li{margin:7px 0;font-size:14px;scroll-margin-top:80px}
ol.refs li:target{background:var(--chg-soft);border-radius:6px}
.vs{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;margin:8px 0}
.vs>div{border:1px solid var(--line);border-radius:10px;padding:10px 14px;background:var(--bg)}
.vs>div.win{border:2px solid var(--new)}
table.heat{font-size:12.5px;margin-top:8px}table.heat td{text-align:center;font-family:Consolas,monospace;padding:6px}table.heat th{font-size:12px;padding:5px}
"""
theme_js = """
(function(){
  const root=document.documentElement, btn=document.getElementById('themeBtn');
  try{const t=localStorage.getItem('lmv3-theme'); if(t) root.dataset.theme=t;}catch(e){}
  btn.onclick=()=>{
    const dark=root.dataset.theme? root.dataset.theme==='dark' : matchMedia('(prefers-color-scheme: dark)').matches;
    root.dataset.theme=dark?'light':'dark';
    try{localStorage.setItem('lmv3-theme',root.dataset.theme);}catch(e){}
  };
  const links=[...document.querySelectorAll('nav.toc a')];
  const map=new Map(links.map(a=>[a.getAttribute('href').slice(1),a]));
  const obs=new IntersectionObserver(es=>{es.forEach(e=>{if(e.isIntersecting){links.forEach(l=>l.classList.remove('active'));const a=map.get(e.target.id);if(a)a.classList.add('active');}})},{rootMargin:'-20% 0px -70% 0px'});
  map.forEach((a,id)=>{const el=document.getElementById(id); if(el) obs.observe(el);});
})();
"""

def build(name, title):
    body = (SCR / f"{name}_body.html").read_text(encoding="utf-8")
    js = (SCR / f"{name}_script.js").read_text(encoding="utf-8")
    html = f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{css}{extra}</style>
</head>
<body>
<button class="theme-btn" id="themeBtn" title="Đổi giao diện sáng/tối">◐ Sáng/Tối</button>
{body}
<script>{theme_js}
{js}</script>
</body>
</html>
"""
    (DOCS / f"{name}_explained.html").write_text(html, encoding="utf-8")
    print("wrote", name, len(html))

for n in sys.argv[1:]:
    build(n, {"p1": "LayoutNet P1 giải thích", "p2": "LayoutNet P2 giải thích"}[n])
