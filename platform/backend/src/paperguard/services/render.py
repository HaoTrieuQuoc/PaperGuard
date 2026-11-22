"""Page images for the viewer and zoomed evidence crops, rendered with PyMuPDF and cached in the job folder."""
from __future__ import annotations

from pathlib import Path

import fitz


class NoSuchPage(LookupError):
    pass


def clamp(v: float, lo: float, hi: float) -> float:
    return min(max(v, lo), hi)


def page_png(pdf: Path, cache_dir: Path, n: int, scale: float) -> Path:
    scale = clamp(scale, 0.3, 4.0)
    cache = cache_dir / f"{n}@{scale:.2f}.png"
    if not cache.exists():
        cache.parent.mkdir(exist_ok=True)
        with fitz.open(pdf) as doc:
            if not 1 <= n <= doc.page_count:
                raise NoSuchPage(n)
            doc[n - 1].get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False).save(cache)
    return cache


def crop_png(pdf: Path, cache_dir: Path, page: int, x0: float, y0: float, x1: float, y1: float, color: str,
             margin: float, scale: float) -> Path:
    """One evidence region (PDF points) with the region outlined. `color` must already be 6 hex digits:
    it is part of the cache file name."""
    from PIL import Image, ImageDraw

    scale, margin = clamp(scale, 0.3, 4.0), clamp(margin, 0, 200)
    cache = cache_dir / f"crop_{page}_{x0:.0f}_{y0:.0f}_{x1:.0f}_{y1:.0f}_{color}.png"
    if not cache.exists():
        cache.parent.mkdir(exist_ok=True)
        with fitz.open(pdf) as doc:
            if not 1 <= page <= doc.page_count:
                raise NoSuchPage(page)
            pg = doc[page - 1]
            r = pg.rect
            # keep a sensible width so a one-word box still shows its line
            cx = (x0 + x1) / 2
            half = max((x1 - x0) / 2 + margin, 120)
            clip = fitz.Rect(max(r.x0, cx - half), max(r.y0, y0 - margin), min(r.x1, cx + half), min(r.y1, y1 + margin))
            pix = pg.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=clip, alpha=False)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            d = ImageDraw.Draw(img)
            rgb = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))
            box = [(x0 - clip.x0 - 3) * scale, (y0 - clip.y0 - 3) * scale, (x1 - clip.x0 + 3) * scale, (y1 - clip.y0 + 3) * scale]
            d.rectangle(box, outline=rgb, width=max(2, int(scale)))
            img.save(cache)
    return cache
