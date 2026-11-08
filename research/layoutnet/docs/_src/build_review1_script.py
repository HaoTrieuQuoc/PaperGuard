"""Build docs/script_review1.html: presenter script for the Review 1 deck, with the slides embedded.

    python build_review1_script.py "C:/Users/.../AI_Capstone_Review1_GFA26AI01 (1).pdf"
"""
import base64
import re
import sys
from pathlib import Path

import fitz

SCR = Path(__file__).parent
OUT = SCR.parent / "script_review1.html"
PDF = Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\S.Regit\Downloads\AI_Capstone_Review1_GFA26AI01 (1).pdf")

doc = fitz.open(PDF)
slides = {}
for i, page in enumerate(doc, 1):
    pix = page.get_pixmap(matrix=fitz.Matrix(1400 / page.rect.width, 1400 / page.rect.width))
    slides[i] = base64.b64encode(pix.tobytes("jpeg", jpg_quality=82)).decode()

body = (SCR / "review1_body.html").read_text(encoding="utf-8")
body = re.sub(r"<!--SLIDE:(\d+)-->",
              lambda m: f'<img src="data:image/jpeg;base64,{slides[int(m.group(1))]}" alt="Slide {m.group(1)}" '
                        f'loading="lazy"><figcaption>Slide {m.group(1)} · bấm để phóng to</figcaption>', body)

toc = "".join(f'<a href="#{sid}"><b>{num}</b> {re.sub("<.*?>", "", title).strip()}</a>'
              for sid, num, title in re.findall(r'<section class="slide" id="(\w+)"[^>]*>\s*<h2><span class="sn">(.+?)</span>(.*?)</h2>', body))

CSS = """
:root{--bg:#f6f4ef;--panel:#fff;--ink:#1f2328;--muted:#5f6670;--line:#e2ded5;--code:#f0ede6;
--accent:#b4441c;--say:#fff7e8;--say-line:#e2a03f;--why:#eef5f3;--why-line:#2f8f7a;--qa:#f3effa;--qa-line:#7b5bc4}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#16181c;--panel:#1f2227;--ink:#e8eaed;--muted:#a0a7b1;
--line:#30343b;--code:#272a30;--accent:#f08a5d;--say:#2c2617;--say-line:#d79a3c;--why:#17282a;--why-line:#4fb39c;--qa:#241f33;--qa-line:#a38be0}}
:root[data-theme="dark"]{--bg:#16181c;--panel:#1f2227;--ink:#e8eaed;--muted:#a0a7b1;--line:#30343b;--code:#272a30;--accent:#f08a5d;
--say:#2c2617;--say-line:#d79a3c;--why:#17282a;--why-line:#4fb39c;--qa:#241f33;--qa-line:#a38be0}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.7 "Segoe UI",system-ui,-apple-system,Roboto,sans-serif}
.layout{display:grid;grid-template-columns:250px minmax(0,1fr);max-width:1440px;margin:0 auto}
nav{position:sticky;top:0;height:100vh;overflow:auto;padding:20px 14px;border-right:1px solid var(--line);font-size:13.5px}
nav h4{margin:0 0 8px;font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
nav a{display:block;padding:4px 8px;border-radius:6px;color:var(--ink);text-decoration:none;line-height:1.35;margin:1px 0}
nav a b{display:inline-block;width:22px;color:var(--accent)}
nav a:hover,nav a.on{background:var(--code)}
.tools{display:flex;flex-direction:column;gap:6px;margin:14px 0}
button{font:inherit;font-size:13.5px;padding:6px 10px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:var(--ink);cursor:pointer;text-align:left}
button.on{background:var(--accent);border-color:var(--accent);color:#fff}
main{padding:28px 32px 100px;min-width:0}
.hero{border-bottom:1px solid var(--line);padding-bottom:16px}
.eyebrow{margin:0;color:var(--accent);font-weight:700;font-size:13px;letter-spacing:.06em;text-transform:uppercase}
h1{font-size:34px;line-height:1.2;margin:6px 0 8px}
.lead{color:var(--muted);max-width:900px;margin:0}
.timeline{display:flex;height:26px;border-radius:6px;overflow:hidden;margin-top:14px;border:1px solid var(--line)}
.timeline a{display:flex;align-items:center;justify-content:center;font-size:11.5px;color:#fff;text-decoration:none;border-right:1px solid rgba(255,255,255,.4);white-space:nowrap;overflow:hidden}
.slide{padding:26px 0 18px;border-bottom:1px solid var(--line);scroll-margin-top:8px}
.slide h2{font-size:24px;margin:0 0 14px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.slide h2 small{font-size:14px;color:var(--muted);font-weight:500}
.sn{display:inline-flex;width:36px;height:36px;border-radius:50%;background:var(--accent);color:#fff;align-items:center;justify-content:center;font-size:17px;flex:0 0 36px}
.slide h2 .time{font-size:13px;color:var(--muted);font-weight:500;margin-left:auto}
.grid{display:grid;grid-template-columns:minmax(0,.9fr) minmax(0,1.1fr);gap:24px;align-items:start}
.thumb{margin:0;position:sticky;top:12px}
.thumb img{width:100%;border-radius:10px;border:1px solid var(--line);display:block;cursor:zoom-in;box-shadow:0 2px 10px rgba(0,0,0,.06)}
.thumb figcaption{font-size:12px;color:var(--muted);margin-top:4px}
.say{background:var(--say);border-left:5px solid var(--say-line);border-radius:0 12px 12px 0;padding:10px 16px;margin-bottom:12px}
.say::before{content:"🎤 Lời nói";display:block;font-size:12px;font-weight:700;color:var(--say-line);letter-spacing:.04em;text-transform:uppercase;margin-bottom:2px}
.say p{margin:6px 0}
details{border-radius:10px;margin:8px 0;border:1px solid var(--line);background:var(--panel)}
details>summary{cursor:pointer;padding:8px 14px;font-weight:600;list-style:none}
details>summary::-webkit-details-marker{display:none}
details>summary::before{content:"▸";display:inline-block;width:16px;transition:transform .15s}
details[open]>summary::before{transform:rotate(90deg)}
details>*:not(summary){margin-left:14px;margin-right:14px}
details>:last-child{margin-bottom:12px}
details.why{border-left:4px solid var(--why-line)}details.why[open]{background:var(--why)}
details.qa{border-left:4px solid var(--qa-line)}details.qa[open]{background:var(--qa)}
.comp-title{font-size:16px;margin:18px 0 6px;color:var(--why-line)}
table{border-collapse:collapse;width:100%;font-size:14px;background:var(--panel);margin:8px 0}
th,td{border:1px solid var(--line);padding:5px 9px;text-align:left;vertical-align:top}
th{background:var(--code)}
code{font-family:Consolas,"Cascadia Mono",monospace;font-size:.9em;background:var(--code);padding:1px 5px;border-radius:4px}
pre{background:var(--code);border:1px solid var(--line);border-radius:8px;padding:10px 12px;overflow:auto;font:12.5px/1.5 Consolas,monospace}
.hint{font-size:13px;color:var(--muted)}
.tw{overflow-x:auto}
ul,ol{padding-left:22px}li{margin:3px 0}
body.say-only details,body.say-only .comp-title{display:none}
body.say-only .say{font-size:18px}
dialog{border:none;padding:0;background:transparent;max-width:96vw}
dialog img{max-width:96vw;max-height:94vh;border-radius:8px;display:block}
dialog::backdrop{background:rgba(0,0,0,.75)}
@media (max-width:1000px){.layout{grid-template-columns:1fr}nav{position:static;height:auto;border-right:none;border-bottom:1px solid var(--line)}
.grid{grid-template-columns:1fr}.thumb{position:static}main{padding:20px 16px 80px}}
"""

JS = """
const COLORS=['#b4441c','#c8692e','#d18b3a','#2f8f7a','#3a7ca5','#5b6ee1','#7b5bc4','#a1559e','#c2477a','#6c8a3a','#8a6d3b','#4d7c8a','#9a4f2e'];
const slides=[...document.querySelectorAll('section.slide[data-min]')];
const total=slides.reduce((a,s)=>a+ +s.dataset.min,0);
const tl=document.getElementById('timeline');
slides.forEach((s,i)=>{const m=+s.dataset.min;
  s.querySelector('h2').insertAdjacentHTML('beforeend',`<span class="time">⏱ ~${String(m).replace('.',',')} phút</span>`);
  tl.insertAdjacentHTML('beforeend',`<a href="#${s.id}" style="flex:${m};background:${COLORS[i%COLORS.length]}" title="Slide ${i+1}: ${m} phút">${i+1}</a>`);});
document.getElementById('total').textContent=String(total).replace('.',',');
const sayBtn=document.getElementById('sayOnly');
sayBtn.onclick=()=>{document.body.classList.toggle('say-only');sayBtn.classList.toggle('on');};
document.getElementById('openAll').onclick=()=>document.querySelectorAll('details').forEach(d=>d.open=true);
document.getElementById('closeAll').onclick=()=>document.querySelectorAll('details').forEach(d=>d.open=false);
const dlg=document.getElementById('zoom');
document.querySelectorAll('.thumb img').forEach(im=>im.onclick=()=>{dlg.querySelector('img').src=im.src;dlg.showModal();});
dlg.onclick=()=>dlg.close();
const links=[...document.querySelectorAll('nav a[href^="#"]')];
const obs=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){links.forEach(a=>a.classList.toggle('on',a.getAttribute('href')==='#'+e.target.id));}}),{rootMargin:'-30% 0px -60% 0px'});
document.querySelectorAll('section.slide').forEach(s=>obs.observe(s));
"""

html = f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Script Review 1 PGLayoutNet</title>
<style>{CSS}</style>
</head>
<body>
<div class="layout">
<nav>
<h4>13 slide · ~<span id="total"></span> phút</h4>
{toc}
<div class="tools">
<button id="sayOnly">🎤 Chỉ lời nói (tập dượt)</button>
<button id="openAll">Mở hết giải thích</button>
<button id="closeAll">Đóng hết giải thích</button>
</div>
</nav>
<main>
{body}
</main>
</div>
<dialog id="zoom"><img alt=""></dialog>
<script>{JS}</script>
</body>
</html>
"""
OUT.write_text(html, encoding="utf-8")
print(OUT, f"{OUT.stat().st_size / 1e6:.2f} MB")
