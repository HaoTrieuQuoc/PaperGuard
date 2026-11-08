"""Pull the two architecture diagrams (section B of P1 and P2) into one page,
plus a light-theme SVG-only page per diagram for PNG export."""
import re, subprocess
from pathlib import Path

DOCS = Path(r"C:\Capstone_PaperGuard\PaperGuard\research\layoutnet\docs")
SCR = Path(__file__).parent
OUT_HTML = DOCS / "kien_truc_layoutnet_v1_v2.html"
IMG = DOCS / "images"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

css = re.search(r"<style>(.*?)</style>", (DOCS / "p1_explained.html").read_text(encoding="utf-8"), re.S).group(1)


def section_b(body):
    return re.search(r'<section id="sB">(.*?)</section>', body, re.S).group(1)


def svg_of(sec):
    return re.search(r"<svg.*?</svg>", sec, re.S).group(0)


def desc_call(js, name):
    m = re.search(r"pgHighlighter\('%s'.*?\n\}\);" % name, js, re.S)
    return m.group(0)


p1b = section_b((SCR / "p1_body.html").read_text(encoding="utf-8"))
p2b = section_b((SCR / "p2_body.html").read_text(encoding="utf-8"))
p1js = (SCR / "p1_script.js").read_text(encoding="utf-8")
p2js = (SCR / "p2_script.js").read_text(encoding="utf-8")
hl_fn = re.search(r"function pgHighlighter.*?\n\}\n", p2js, re.S).group(0)

# drop the original h2 + intro paragraph; we write our own
strip = lambda s: re.sub(r"^\s*<h2>.*?</h2>\s*<p>.*?</p>", "", s, flags=re.S)

page = f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kiến trúc LayoutNet v1 v2</title>
<style>{css}
.wrap{{max-width:1100px;margin:0 auto;padding:32px 16px 80px}}
.legend-row{{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0 4px}}
.note{{min-height:64px}}
.dl{{font-size:14px;color:var(--muted)}}
</style>
</head>
<body>
<div class="wrap">
<header class="hero">
<h1>Kiến trúc LayoutNet v1 và v2</h1>
<p>Hai sơ đồ định vị mọi thay đổi trên khung LayoutLMv3ForTokenClassification, chia 5 tầng từ đầu vào tới hàm mục tiêu. Bấm từng nút để làm nổi bật một lựa chọn và đọc nó nằm ở đâu, làm gì, bao nhiêu tham số.</p>
<p class="dl">Ảnh PNG: <a href="images/kien_truc_layoutnet_v1.png">kien_truc_layoutnet_v1.png</a> · <a href="images/kien_truc_layoutnet_v2.png">kien_truc_layoutnet_v2.png</a></p>
</header>

<section id="v1">
<h2>1. LayoutNet v1 (P1): LayoutLMv3 → v1</h2>
<div class="legend-row"><span class="pill" style="background:var(--code);color:var(--muted)">xám = LayoutLMv3 gốc</span><span class="pill n">xanh = v1 thêm</span><span class="pill c">vàng = v1 thay</span></div>
{strip(p1b)}
</section>

<section id="v2">
<h2>2. LayoutNet v2 (P2): v1 → v2</h2>
<div class="legend-row"><span class="pill" style="background:var(--code);color:var(--muted)">xám = LayoutLMv3 gốc</span><span class="pill n">xanh nét đứt = có từ v1, v2 giữ</span><span class="pill c">vàng = v2 thêm / thay / chuyển</span><span class="pill x">đỏ gạch = v2 bỏ</span></div>
{strip(p2b)}
</section>
</div>
<script>
{hl_fn}
{desc_call(p1js, 'p1Btns')}
{desc_call(p2js, 'p2Btns')}
</script>
</body>
</html>
"""
OUT_HTML.write_text(page, encoding="utf-8")

# --- PNG export: light theme, SVG only, 3x scale ---
IMG.mkdir(exist_ok=True)
tmp = SCR / "_png_tmp"
tmp.mkdir(exist_ok=True)
for name, sec in (("v1", p1b), ("v2", p2b)):
    svg = svg_of(sec)
    w, h = map(int, re.search(r'viewBox="0 0 (\d+) (\d+)"', svg).groups())
    svg = svg.replace("<svg ", f'<svg width="{w}" height="{h}" ', 1)
    f = tmp / f"{name}.html"
    f.write_text(f"""<!doctype html><html data-theme="light"><head><meta charset="utf-8"><style>{css}
html,body{{margin:0;padding:0;background:#fff}} svg{{display:block}}</style></head><body>{svg}</body></html>""", encoding="utf-8")
    png = IMG / f"kien_truc_layoutnet_{name}.png"
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=3", f"--window-size={w},{h}",
                    f"--screenshot={png}", f.as_uri()], check=True, capture_output=True)
    print(png, png.stat().st_size)
for f in tmp.iterdir():
    f.unlink()
tmp.rmdir()
print(OUT_HTML)
