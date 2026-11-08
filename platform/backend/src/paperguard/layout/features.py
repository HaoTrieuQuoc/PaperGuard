"""Model input features. Constants and rules are copied from kaggle/p2_pglayoutnet/p2_pglayoutnet.py:
any change here changes what the trained model sees."""
import re

import numpy as np

CLASS_NAMES = ["abstract_block", "author_block", "body_text", "caption", "equation", "figure", "ignore",
               "keywords_block", "references_block", "section_heading", "table", "title"]
MAX_LEN = 512
SIZE_EDGES = [0.7, 0.85, 0.95, 1.05, 1.2, 1.5, 2.0]
N_SIZE = len(SIZE_EDGES) + 2
REGION_EDGES = [0.01, 0.05, 0.15, 0.4]
N_REGION = len(REGION_EDGES) + 3
DOCPOS = ["first", "early", "middle", "late", "last"]
N_DOCPOS = len(DOCPOS) + 1
MAX_BLOCKS = 256
REGION_KINDS = ["none", "rules", "vector", "raster"]
N_RKIND = len(REGION_KINDS) + 1
DENSITY_EDGES = [0.5, 1.5, 3.0]
N_DENSITY = len(DENSITY_EDGES) + 3
MAX_BLOCK_CARRY = 128
THIN_RULES_FRAC = 0.8
FONT_GROUPS = ["regular", "math", "mono", "sans", "unknown"]
N_FONT = len(FONT_GROUPS) + 1
MATH_RE = re.compile(r"CMMI|CMSY|CMEX|CMBSY|CMMIB|MSBM|MSAM|EUFM|EUSM|RSFS|Math|Symbol|STIX|wasy|esint", re.I)
MONO_RE = re.compile(r"CMTT|SFTT|Courier|Mono|Inconsolata|Consolas|txtt", re.I)
SANS_RE = re.compile(r"Arial|Helvetica|DejaVuSans|Calibri|CMSS|SFSS|Verdana|Roboto|Sans", re.I)
UNKNOWN_RE = re.compile(r"^(F\d+|T\d+|Type3)$")
BOLD_RE = re.compile(r"bold|black|heavy|semibold|demi|CMBX|SFBX|CMB\d|CMSSBX|\.B$|-B$|Medi", re.I)
ITALIC_RE = re.compile(r"italic|oblique|CMTI|SFTI|CMSL|SFSL|CMMI", re.I)


def font_group(name):
    if MATH_RE.search(name):
        return 2
    if MONO_RE.search(name):
        return 3
    if SANS_RE.search(name):
        return 4
    if UNKNOWN_RE.match(name):
        return 5
    return 1


def docpos_id(page, n_pages):
    if page == 1:
        return 1
    if page == n_pages:
        return 5
    f = (page - 1) / max(n_pages - 1, 1)
    return 2 if f <= 1 / 3 else (3 if f <= 2 / 3 else 4)


def style_flags(r):
    """Bold / italic per word as the model sees them: PDF flag OR font-name pattern."""
    fonts = r["fonts"]
    fid = np.asarray(r["font_id"], dtype=np.int64)
    bold_of_font = np.array([bool(BOLD_RE.search(f)) for f in fonts] or [False])
    ital_of_font = np.array([bool(ITALIC_RE.search(f)) for f in fonts] or [False])
    bold = np.asarray(r["bold"], dtype=bool) | bold_of_font[fid]
    italic = np.asarray(r["italic"], dtype=bool) | ital_of_font[fid]
    return bold, italic


def word_features(r, w, h):
    sizes = np.asarray(r["font_size"], dtype=np.float32)
    body = float(np.median(sizes)) if len(sizes) else 10.0
    size_id = (np.digitize(sizes / max(body, 1e-3), SIZE_EDGES) + 1).astype(np.int8)
    fonts = r["fonts"]
    fid = np.asarray(r["font_id"], dtype=np.int64)
    grp_of_font = np.array([font_group(f) for f in fonts] or [1], dtype=np.int8)
    b, i = style_flags(r)
    bold = b.astype(np.int8) + 1
    italic = i.astype(np.int8) + 1
    grp = grp_of_font[fid]
    n = len(sizes)
    region, kind, density = (np.ones(n, dtype=np.int8) for _ in range(3))
    regs = r["regions"]
    if regs and n:
        rb = np.asarray([g["bbox"] for g in regs], dtype=np.float32)
        area_pt = np.maximum((rb[:, 2] - rb[:, 0]) * (rb[:, 3] - rb[:, 1]), 1.0)
        wb = np.asarray(r["bboxes"], dtype=np.float32)
        cx, cy = (wb[:, 0] + wb[:, 2]) / 2, (wb[:, 1] + wb[:, 3]) / 2
        inside = (cx[:, None] >= rb[None, :, 0]) & (cx[:, None] <= rb[None, :, 2]) & \
                 (cy[:, None] >= rb[None, :, 1]) & (cy[:, None] <= rb[None, :, 3])
        has = inside.any(1)
        smallest = np.where(inside, area_pt[None, :], np.inf).argmin(1)
        reg_kind = np.array([4 if g["n_img"] > 0 else
                             (2 if g["n_path"] > 0 and g["n_thin"] / g["n_path"] >= THIN_RULES_FRAC else 3)
                             for g in regs], dtype=np.int8)
        reg_density = inside.sum(0) / area_pt * 1000.0
        reg_dens_id = (np.digitize(reg_density, DENSITY_EDGES) + 2).astype(np.int8)
        k = smallest[has]
        region[has] = (np.digitize(area_pt[k] / (w * h), REGION_EDGES) + 2).astype(np.int8)
        kind[has] = reg_kind[k]
        density[has] = reg_dens_id[k]
    return np.stack([size_id, bold, italic, grp, region, kind, density], axis=1)


def norm_boxes(r):
    w, h = r["page_size"]
    b = np.asarray(r["bboxes"], dtype=np.float32).reshape(-1, 4) / np.array([w, h, w, h], dtype=np.float32) * 1000
    b = np.clip(np.round(b), 0, 1000).astype(np.int64)
    b[:, 2] = np.maximum(b[:, 2], b[:, 0])
    b[:, 3] = np.maximum(b[:, 3], b[:, 1])
    return b


def chunk_page(word_ids, block_ids, max_tokens=MAX_LEN - 2):
    """Same rule as training: <= 510 sub-tokens per chunk, never split a short block.
    ``word_ids`` is the tokenizer's sub-token -> word map for the whole page (no special tokens)."""
    n = len(block_ids)
    counts = np.bincount([i for i in word_ids if i is not None], minlength=n)
    cum = np.concatenate([[0], np.cumsum(counts)])
    chunks, start = [], 0
    while start < n:
        end = start
        while end < n and cum[end + 1] - cum[start] <= max_tokens:
            end += 1
        end = max(end, start + 1)
        if end < n:
            b_start = end
            while b_start > start and block_ids[b_start - 1] == block_ids[end]:
                b_start -= 1
            if b_start > start and cum[end] - cum[b_start] <= MAX_BLOCK_CARRY:
                end = b_start
        chunks.append((start, end))
        start = end
    return chunks
