"""Embed the diagram SVGs into docs/platform/diagrams/index.html so the page works as a single file.

The SVG files stay the editable source. Re-run after changing one of them:

    python scripts/build_diagram_page.py
"""
import base64
import re
from pathlib import Path

DIR = Path(__file__).resolve().parents[3] / "docs" / "platform" / "diagrams"


def main():
    page = DIR / "index.html"
    html = page.read_text(encoding="utf-8")

    def embed(m):
        svg = (DIR / m.group(2)).read_bytes()
        return f'{m.group(1)}data:image/svg+xml;base64,{base64.b64encode(svg).decode()}"'

    # <img data-src="01_….svg" src="…">: data-src names the source file, src gets its current content
    html = re.sub(r'(<img data-src="([^"]+)" src=")[^"]*"', embed, html)
    page.write_text(html, encoding="utf-8")
    print(f"embedded {html.count('data:image/svg+xml')} diagrams -> {page}")


if __name__ == "__main__":
    main()
