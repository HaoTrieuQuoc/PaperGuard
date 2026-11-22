"""Rebuild simple tables (rows, columns, header, row labels, group labels) from word boxes.

Scope is what the project proposal calls "bảng đơn giản": one header block on top (one or more rows, spanning
headers allowed), label columns on the left, number cells on the right, group labels either in their own row or in
a first column (also vertically centred multirow labels). Horizontal rules (booktabs) are used to split groups.
Complex tables are not guessed at: cells that cannot be tied to a header are left out, never compared.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from statistics import median

from .document import Word
from .numbers import Number, parse_number

MISSING_RE = re.compile(r"^(?:-|–|—|n/?a|N/?A|×|✕|[✓✔✗✘]{1,3}|/)$")
CELL_NUM_RE = re.compile(r"^[(\[]?[-+−]?(?:\d{1,3}(?:,\d{3})+|\d+)?(?:\.\d+)?(?:[eE][-+−]?\d+)?\s?[kKMB]?\s?%?"
                         r"(?:\s?(?:±|\+/-)\s?\d+(?:\.\d+)?\s?%?)?[)\]]?[*†‡§¶⋆∗]*$")
MARKS = "*†‡§¶⋆∗"


@dataclass
class Cell:
    text: str
    bbox: list
    words: list
    number: Number | None = None
    missing: bool = False
    pair: int = -1                         # 0 / 1: left / right half of a "80.9/77.7" cell
    joined: str = ""                       # on the left half: the cell as printed

    @property
    def xc(self):
        return (self.bbox[0] + self.bbox[2]) / 2


@dataclass
class TableCell:
    """One number of a table with everything that names it."""
    value: Number
    text: str
    bbox: list
    row: int
    col: int
    row_label: str
    groups: list
    group_headers: list
    label_header: str
    col_header: list                       # header texts above the column, top -> bottom
    row_text: str
    label_parts: list = field(default_factory=list)   # [(label column header, text)] left -> right


@dataclass
class Table:
    table_id: str
    label: str                             # "Table 2"
    number: int | str | None
    page: int
    bbox: list
    caption: str
    caption_bbox: list | None
    cells: list = field(default_factory=list)
    header_rows: int = 0
    n_rows: int = 0
    n_cols: int = 0
    notes: list = field(default_factory=list)


def _union(boxes):
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def _is_number_cell(text: str) -> Number | None:
    t = re.sub(r"(\d)\s*\.\s+(\d)|(\d)\s+\.\s*(\d)", lambda m: (m.group(1) or m.group(3)) + "." +
               (m.group(2) or m.group(4)), text.strip()).replace("−", "-")
    t = re.sub(r"\s+([)\]])", r"\1", re.sub(r"([(\[])\s+", r"\1", t))   # "( +9.27 )" glued from three words
    if not t or not CELL_NUM_RE.match(t) or not re.search(r"\d", t) or t.startswith("["):
        return None                                       # "[12]" is a citation, not a value
    n = parse_number(t.rstrip(MARKS))
    return n


ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11,
         "XII": 12, "XIII": 13, "XIV": 14, "XV": 15}
CAPTION_TEXT_RE = re.compile(r"^\s*(?:TABLE|Table)\s+([IVX]{1,5}|\d{1,2})\b[.:]?")


def _extra_captions(paper: dict) -> list[dict]:
    """Table captions the layout did not list: IEEE style "TABLE III" (often in small caps, read as a table or
    caption block). Only for numbers that have no table caption yet."""
    have = {(c["page"], c.get("number")) for c in paper.get("captions", []) if c.get("kind") == "table"}
    numbers = {c.get("number") for c in paper.get("captions", []) if c.get("kind") == "table"}
    out = []
    for b in paper.get("blocks", []):
        if b["label"] not in ("caption", "table"):
            continue
        m = CAPTION_TEXT_RE.match(b.get("text") or "")
        if not m:
            continue
        num = ROMAN.get(m.group(1)) or (int(m.group(1)) if m.group(1).isdigit() else None)
        if num is None or (b["page"], num) in have or num in numbers:
            continue
        out.append({"id": b["id"], "kind": "table", "number": num, "page": b["page"], "bbox": b["bbox"],
                    "text": b.get("text", ""), "_from_block": True})
        have.add((b["page"], num))
    return out


def _block_run(paper: dict, cap: dict) -> list[float] | None:
    """Area of the "table" blocks right below (else right above) a caption, up to the first other block."""
    cb = cap.get("bbox")
    if not cb:
        return None
    # only blocks under / over the caption itself: a table set beside another one has its own caption
    blocks = [b for b in paper.get("blocks", []) if b["page"] == cap["page"] and b["id"] != cap.get("id")
              and b["label"] not in ("ignore",) and cb[0] - 30 <= (b["bbox"][0] + b["bbox"][2]) / 2 <= cb[2] + 30]
    for direction in ("below", "above"):
        if direction == "below":
            seq = sorted([b for b in blocks if b["bbox"][1] >= cb[3] - 2], key=lambda b: b["bbox"][1])
        else:
            seq = sorted([b for b in blocks if b["bbox"][3] <= cb[1] + 2], key=lambda b: -b["bbox"][3])
        run, edge = [], cb[3] if direction == "below" else cb[1]
        for b in seq:
            gap = b["bbox"][1] - edge if direction == "below" else edge - b["bbox"][3]
            if b["label"] != "table" or gap > 22:
                break
            run.append(b)
            edge = max(edge, b["bbox"][3]) if direction == "below" else min(edge, b["bbox"][1])
        if run:
            return _union([b["bbox"] for b in run])
    return None


def _usable(o: dict, cap: dict, caps: list[dict]) -> bool:
    """An object linked to a table caption is its table only if it is a table and close to the caption (a figure
    at the page top is not). A box that runs into another caption is cropped later, not dropped."""
    if (o.get("kind") or o.get("label")) != "table" or not cap.get("bbox"):
        return (o.get("kind") or o.get("label")) == "table"
    cb, ob = cap["bbox"], o["bbox"]
    return max(0.0, ob[1] - cb[3], cb[1] - ob[3]) <= 80


def _crop_at_other_captions(box: list[float], cap: dict, caps: list[dict], page: int) -> list[float]:
    """A table box that runs into the next table's (or a figure's) caption stops at that caption."""
    cb = cap.get("bbox")
    if not cb:
        return box
    x0, y0, x1, y1 = box
    for c in caps:
        o = c.get("bbox")
        if c["page"] != page or c.get("id") == cap.get("id") or not o or _overlap(x0, x1, o[0], o[2]) <= 0:
            continue
        if o[1] >= cb[3] - 1 and y0 - 2 <= o[1] <= y1:      # another caption below ours, inside the box
            y1 = min(y1, o[1] - 0.5)
        elif o[3] <= cb[1] + 1 and y0 <= o[3] <= y1 + 2:     # another caption above ours, inside the box
            y0 = max(y0, o[3] + 0.5)
    return [x0, y0, x1, y1] if y1 - y0 > 8 else box


def table_regions(paper: dict) -> list[dict]:
    """Table captions with the page area of their table (all object parts linked to the caption)."""
    out = []
    objs = paper.get("objects", [])
    caps = [c for c in paper.get("captions", []) if c.get("bbox")]
    for cap in [c for c in paper.get("captions", []) if c.get("kind") == "table"] + _extra_captions(paper):
        parts = [o for o in objs if o.get("caption") == cap["id"] and o["page"] == cap["page"] and _usable(o, cap, caps)]
        run = _block_run(paper, cap)
        if not parts and run is None and cap.get("bbox"):   # layout found the table but did not link it: nearest free one
            free = [o for o in objs if o["page"] == cap["page"] and not o.get("caption")
                    and (o.get("kind") or o.get("label")) == "table" and _usable(o, cap, caps)]
            cy = (cap["bbox"][1] + cap["bbox"][3]) / 2
            if free:
                parts = [min(free, key=lambda o: abs((o["bbox"][1] + o["bbox"][3]) / 2 - cy))]
        if not parts and run is None:
            continue
        box = _union([o["bbox"] for o in parts]) if parts else run
        box = _crop_at_other_captions(box, cap, caps, cap["page"])
        if parts and run is not None and _overlap(box[0], box[2], run[0], run[2]) > 0 \
                and run[0] >= box[0] - 20 and run[2] <= box[2] + 20:
            box = _union([box, run])                   # a header line the object box left out
        cb = cap.get("bbox")
        if cb and not cap.get("_from_block"):           # the band between caption and table belongs to the table
            if 0 < box[1] - cb[3] < 25:
                box = [box[0], cb[3] + 0.5, box[2], box[3]]
            elif 0 < cb[1] - box[3] < 25:
                box = [box[0], box[1], box[2], cb[1] - 0.5]
        out.extend(_split_subtables({"caption": cap, "page": cap["page"], "bbox": box}, paper))
    return out


SUB_RE = re.compile(r"^\(([a-f])\)$")


def _split_subtables(region: dict, paper: dict) -> list[dict]:
    """'Table 1' holding sub-tables '(a)' and '(b)' side by side or stacked: one region per sub-table."""
    box = region["bbox"]
    words = [w for w in (paper.get("_words_by_page") or {}).get(region["page"], [])
             if box[0] - 2 <= (w.bbox[0] + w.bbox[2]) / 2 <= box[2] + 2 and box[1] - 2 <= (w.bbox[1] + w.bbox[3]) / 2 <= box[3] + 2]
    marks = sorted(((SUB_RE.match(w.text).group(1), w) for w in words if SUB_RE.match(w.text)), key=lambda m: m[0])
    letters = [m[0] for m in marks]
    if len(marks) < 2 or letters != [chr(ord("a") + i) for i in range(len(letters))]:
        return [region]
    ys = [m[1].bbox[1] for m in marks]
    xs = [m[1].bbox[0] for m in marks]
    out = []
    side = max(ys) - min(ys) < 6 and all(xs[i] < xs[i + 1] for i in range(len(xs) - 1))
    stacked = all(ys[i] < ys[i + 1] - 6 for i in range(len(ys) - 1))
    if not (side or stacked):
        return [region]
    for i, (letter, w) in enumerate(marks):
        if side:
            x0 = box[0] if i == 0 else w.bbox[0] - 2
            x1 = box[2] if i == len(marks) - 1 else marks[i + 1][1].bbox[0] - 2
            sub = [x0, box[1], x1, box[3]]
        else:
            y0 = box[1] if i == 0 else w.bbox[1] - 1
            y1 = box[3] if i == len(marks) - 1 else marks[i + 1][1].bbox[1] - 1
            sub = [box[0], y0, box[2], y1]
        cap = dict(region["caption"], number=f"{region['caption'].get('number')}{letter}")
        out.append({"caption": cap, "page": region["page"], "bbox": sub})
    return out


def horizontal_rules(pdf_page, box) -> list[float]:
    """y of horizontal lines crossing at least 30% of the table width (booktabs rules, \\hline)."""
    if pdf_page is None:
        return []
    ys = []
    width = box[2] - box[0]
    try:
        drawings = pdf_page.get_drawings()
    except Exception:
        return []
    for d in drawings:
        for it in d.get("items", []):
            if it[0] == "l":
                p0, p1 = it[1], it[2]
                if abs(p0.y - p1.y) < 1.0 and abs(p1.x - p0.x) >= 0.3 * width:
                    ys.append((p0.y + p1.y) / 2)
            elif it[0] == "re":
                r = it[1]
                if r.height < 1.6 and r.width >= 0.3 * width:
                    ys.append((r.y0 + r.y1) / 2)
    ys = [y for y in ys if box[1] - 4 <= y <= box[3] + 4]
    ys.sort()
    dedup = []
    for y in ys:
        if not dedup or y - dedup[-1] > 1.5:
            dedup.append(y)
    return dedup


def _rows(words: list[Word]) -> list[list[Word]]:
    ws = sorted(words, key=lambda w: ((w.bbox[1] + w.bbox[3]) / 2, w.bbox[0]))
    hs = [w.bbox[3] - w.bbox[1] for w in ws]
    tol = 0.42 * (median(hs) if hs else 8.0)
    rows: list[list[Word]] = []
    centers: list[float] = []
    for w in ws:
        c = (w.bbox[1] + w.bbox[3]) / 2
        if rows and abs(c - centers[-1]) <= tol:
            rows[-1].append(w)
            centers[-1] = sum((x.bbox[1] + x.bbox[3]) / 2 for x in rows[-1]) / len(rows[-1])
        else:
            rows.append([w])
            centers.append(c)
    return [sorted(r, key=lambda w: w.bbox[0]) for r in rows]


def _numlike(t: str) -> bool:
    return _is_number_cell(t) is not None or bool(MISSING_RE.match(t.strip())) or _pair_like(t)


def _pair_like(t: str) -> bool:
    m = PAIR_RE.match(re.sub(r"\s+", " ", t.replace("−", "-")).strip())
    return bool(m) and any("." in g or "%" in g for g in m.groups())


PAIR_RE = re.compile(r"^([-+]?\d*\.?\d+%?[*†‡§¶⋆∗]*)\s?/\s?([-+]?\d*\.?\d+%?[*†‡§¶⋆∗]*)$")


def _split_pair(c: Cell) -> list[Cell]:
    """"80.9/77.7" (MNLI m/mm, Acc/F1) holds two values: two cells, each over its own part of the box. Pairs of
    integers ("96/96", "4/935", "0/100") are settings or counts and stay one label cell as before."""
    t = re.sub(r"\s+", " ", c.text.replace("−", "-")).strip()
    m = PAIR_RE.match(t)
    if not m or not any("." in g or "%" in g for g in m.groups()):
        return [c]
    out: list[Cell] = []
    x0, x1 = c.bbox[0], c.bbox[2]
    cut = (t.index("/") + 0.5) / len(t)
    for k, (g, a, b) in enumerate(((m.group(1), 0.0, cut), (m.group(2), cut, 1.0))):
        n = _is_number_cell(g)
        if n is None:
            return [c]
        h = Cell(g, [x0 + a * (x1 - x0), c.bbox[1], x0 + b * (x1 - x0), c.bbox[3]], c.words, n, pair=k,
                 joined=t if k == 0 else "")
        out.append(h)
    return out


def _pair_partners(cols: list[list[Cell]]) -> dict[int, int]:
    """Column k holds left halves of "a/b" cells and column k+1 their right halves: {k: k+1, k+1: k}."""
    def side(g):                                          # most cells are halves, all on the same side
        vals = [c for c in g if c.number is not None]
        ps = {c.pair for c in vals if c.pair >= 0}
        n = sum(1 for c in vals if c.pair >= 0)
        return ps.pop() if len(ps) == 1 and n >= 0.5 * len(vals) else -1
    out = {}
    for k in range(len(cols) - 1):
        if side(cols[k]) == 0 and side(cols[k + 1]) == 1:
            out[k], out[k + 1] = k + 1, k
    return out


def _split_pair_headers(cols: list[list[Cell]], col_header: list[list[str]]) -> None:
    """The two halves of "80.9/77.7" share the header over them: "MNLI-m/mm" -> "MNLI-m" and "MNLI-mm",
    "Acc/F1" -> "Acc" and "F1". A header without one "a/b" word stays shared."""
    for k, j in _pair_partners(cols).items():
        if j != k + 1 or not col_header[k] or col_header[k] != col_header[k + 1]:
            continue
        toks = col_header[k][-1].split()
        hit = [i for i, w in enumerate(toks) if w.count("/") == 1 and all(w.split("/"))
               and re.search(r"[A-Za-z]", w)]
        if len(hit) != 1:
            continue
        i = hit[0]
        w = toks[i]
        lo, hi = w[:len(w) - len(w.lstrip("(["))], w[len(w.rstrip(")]")):]        # "(f1/acc)" -> "(f1)", "(acc)"
        a, b = w[len(lo):len(w) - len(hi)].split("/")
        if "-" in a and "-" not in b:                     # "MNLI-m/mm": the right half keeps the prefix
            b = a.rsplit("-", 1)[0] + "-" + b
        col_header[k] = col_header[k][:-1] + [" ".join(toks[:i] + [lo + a + hi] + toks[i + 1:])]
        col_header[k + 1] = col_header[k + 1][:-1] + [" ".join(toks[:i] + [lo + b + hi] + toks[i + 1:])]


def _subscript(w: Word, prev: Word, g: float) -> bool:
    """"S", "2", "-DHCN" / "L", "2", "-SP": a small digit touching a word is part of that name (S2-DHCN), not a cell."""
    hw, hp = w.bbox[3] - w.bbox[1], prev.bbox[3] - prev.bbox[1]
    return g <= 1.0 and bool(re.fullmatch(r"\d{1,2}", w.text)) and prev.text[-1:].isalpha() and hw < 0.8 * hp


def _key_columns(cols: list[list[Cell]], data_rows: list[list[Cell]], first_num_x: float) -> set[int]:
    """Leftmost columns that key the rows: every value a distinct integer (no %), at least 3 rows, no label text
    left of them in most rows, and at least one later column of decimals (the data)."""
    if len(cols) < 2 or not data_rows:
        return set()
    with_label = sum(1 for cs in data_rows if any(c.number is None and not c.missing and c.text.strip()
                                                  and (c.bbox[0] + c.bbox[2]) / 2 < first_num_x for c in cs))
    if with_label > 0.3 * len(data_rows):
        return set()
    def keyish(g):
        vals = [c.number for c in g if c.number is not None]
        return (len(vals) >= 3 and len(vals) >= 0.8 * len(data_rows)
                and all(v.decimals == 0 and "%" not in (v.unit or "") and v.std is None for v in vals)
                and len({v.value for v in vals}) >= 0.7 * len(vals))
    out = set()
    for k, g in enumerate(cols):
        if not keyish(g):
            break
        out.add(k)
    rest = [g for k, g in enumerate(cols) if k not in out]
    if not out or not any(c.number is not None and c.number.decimals > 0 for g in rest for c in g):
        return set()
    return out


def _cells(row: list[Word], gap: float, cuts: tuple = ()) -> list[Cell]:
    cells: list[list[Word]] = []
    glued: set[int] = set()
    for w in row:
        if cells:
            prev = cells[-1][-1]
            g = w.bbox[0] - prev.bbox[2]
            if _subscript(w, prev, g) or (id(prev) in glued and g <= 1.0 and not _numlike(w.text)):
                glued.add(id(w))                          # subscript, and the rest of the name right after it
                cells[-1].append(w)
                continue
            if g > 0.8 and any(abs(w.bbox[0] - x) <= 2.5 for x in cuts):
                cells.append([w])                         # a column every row starts at: split even on a small gap
                continue
            # "Count [6]" written as "[", "6", "]" with no gap: a citation inside the label, not a number cell
            # (a number in parentheses, "( +9.27 )", stays a cell of its own as before)
            if g <= 1.5 and (prev.text.endswith("[") or w.text.startswith("]")
                             or (prev.text.endswith("(") and not _numlike(w.text))
                             or (w.text.startswith(")") and not _numlike(prev.text))):
                cells[-1].append(w)
                continue
            # "86.7", "/35.5" or "53.60/", "0.77803": one "a/b" cell the PDF wrote in two words
            if g <= 1.5 * gap and ((w.text.startswith("/") and _numlike(prev.text) and _numlike(w.text[1:]))
                                   or (prev.text.endswith("/") and _numlike(prev.text[:-1]) and _numlike(w.text))):
                cells[-1].append(w)
                continue
            dash_in_label = (w.text in ("-", "–") and prev.text[-1:].isalpha()) or                 (prev.text in ("-", "–") and len(cells[-1]) > 1 and w.text[:1].isalpha())
            if dash_in_label and g <= 2 * gap:            # "Silhouette Score - Rows": one label, not a missing cell
                cells[-1].append(w)
                continue
            pm = prev.text.endswith(("±", "+/-")) or w.text.startswith(("±", "+/-"))
            times = prev.text in ("×", "x") or w.text in ("×", "x")          # "640 × 640" is one label
            num_edge = _numlike(prev.text) or _numlike(w.text)
            dotted = w.text in (".", "·") or prev.text in (".", "·") or w.text.startswith(".") and g <= 2
            if dotted and g <= 2.5:                       # "5 . 22": a number the PDF wrote in three pieces
                cells[-1].append(w)
                continue
            if (pm and g <= 2.5 * gap) or (times and g <= 2 * gap) or (g <= gap and not num_edge):
                cells[-1].append(w)
                continue
        cells.append([w])
    out = []
    for ws in cells:
        text = " ".join(w.text for w in ws)
        c = Cell(text, _union([w.bbox for w in ws]), ws)
        c.number = _is_number_cell(text)
        c.missing = c.number is None and bool(MISSING_RE.match(text.strip()))
        out.extend(_split_pair(c) if c.number is None and not c.missing and "/" in text else [c])
    return out


def _cluster_x(cells: list[Cell], tol: float) -> list[list[Cell]]:
    cs = sorted(cells, key=lambda c: c.xc)
    groups: list[list[Cell]] = []
    for c in cs:
        other = c.pair >= 0 and groups and any(x.pair == 1 - c.pair for x in groups[-1])
        if groups and c.xc - groups[-1][-1].xc <= tol and not other:   # the halves of "80.9/77.7" are two columns
            groups[-1].append(c)
        else:
            groups.append([c])
    return groups


STD_RE = re.compile(r"^\(\s*\d*\.?\d+\s*\)$")   # a signed "(+9.27)" is a gain, not a spread


def _drop_std_cols(cols: list[list[Cell]]) -> list[list[Cell]]:
    """'0.421 (0.1)': a column of bracketed spreads next to a value column is not a column of its own."""
    def spread(g):
        vals = [c for c in g if not c.missing]
        return len(vals) >= 2 and all(STD_RE.match(c.text.strip()) for c in vals)
    keep = [g for g in cols if not spread(g)]
    return keep if keep else cols


def _overlap(a0, a1, b0, b1):
    return max(0.0, min(a1, b1) - max(a0, b0))


def _merge_intervals(cells: list[Cell]) -> list[list[Cell]]:
    """Columns of label cells: cells whose x-ranges overlap belong to the same column (left- or centre-aligned)."""
    cs = sorted(cells, key=lambda c: c.bbox[0])
    cols: list[list[Cell]] = []
    spans: list[list[float]] = []
    for c in cs:
        for k, sp in enumerate(spans):
            ov = _overlap(c.bbox[0], c.bbox[2], sp[0], sp[1])
            if ov > 0.3 * min(c.bbox[2] - c.bbox[0], sp[1] - sp[0]) or abs(c.bbox[0] - sp[0]) <= 3:
                cols[k].append(c)
                sp[0], sp[1] = min(sp[0], c.bbox[0]), max(sp[1], c.bbox[2])
                break
        else:
            cols.append([c])
            spans.append([c.bbox[0], c.bbox[2]])
    order = sorted(range(len(cols)), key=lambda k: spans[k][0])
    return [cols[k] for k in order]


FLAG_MARKS = {"✓", "✔", "✗", "✘", "×", "✕", "✓✓"}
CHECKED = ("✓", "✔")


GROUP_HDR_RE = re.compile(r"^(?:data\s?sets?|benchmarks?|tasks?|domains?|settings?|scenarios?|categor(?:y|ies)|"
                          r"type|group|attacks?|corpus)$", re.I)


def build_table(region: dict, words: list[Word], pdf_page=None) -> Table | None:
    cap = region["caption"]
    box = region["bbox"]
    cb = cap.get("bbox")
    inside = [w for w in words if box[0] - 2 <= (w.bbox[0] + w.bbox[2]) / 2 <= box[2] + 2
              and box[1] - 2 <= (w.bbox[1] + w.bbox[3]) / 2 <= box[3] + 2
              and not (cb and cb[0] - 1 <= (w.bbox[0] + w.bbox[2]) / 2 <= cb[2] + 1
                       and cb[1] - 1 <= (w.bbox[1] + w.bbox[3]) / 2 <= cb[3] + 1)]
    inside = [w for w in inside if w.label not in ("caption", "section_heading", "references_block")]
    num = cap.get("number")
    t = Table(f"table-{num}", f"Table {num}", num, cap["page"], [round(v, 2) for v in box], cap.get("text", ""), cb)
    if len(inside) < 4:
        t.notes.append("Không đọc được chữ trong bảng (có thể bảng là ảnh).")
        return t
    rows = _rows(inside)
    gaps = [r[i + 1].bbox[0] - r[i].bbox[2] for r in rows for i in range(len(r) - 1)]
    hmed = median([w.bbox[3] - w.bbox[1] for w in inside])
    small = [g for g in gaps if 0 <= g < 0.6 * hmed]
    gap = max(3.2, min(0.55 * hmed, 2.4 * (median(small) if small else 2.5)))
    grid = [_cells(r, gap) for r in rows]
    centers = [sum((w.bbox[1] + w.bbox[3]) / 2 for w in r) / len(r) for r in rows]

    def is_data(cells):
        nums = [c for c in cells if c.number is not None]
        labels = [c for c in cells if c.number is None and not c.missing]
        if len(nums) < len(labels) - 2:                   # "AP 50 AP 75 AP S": a header with subscripts
            return False
        return len(nums) >= 2 or (len(nums) >= 1 and (labels or any(c.missing for c in cells)))

    first_data = next((i for i, cs in enumerate(grid) if is_data(cs)), None)
    while first_data is not None:                         # "(a) L2-err. over 5 runs" over "task SGPD Euler": both header
        nxt = first_data + 1
        if nxt < len(grid) - 1 and not is_data(grid[nxt]) and len(grid[nxt]) >= 3 \
                and all(c.number is None and not c.missing for c in grid[nxt]) and is_data(grid[nxt + 1]) \
                and first_data <= 1 and all(c.number.value == int(c.number.value) and abs(c.number.value) <= 10
                                            for c in grid[first_data] if c.number is not None):
            first_data = next((i for i in range(nxt + 1, len(grid)) if is_data(grid[i])), None)
        else:
            break
    if first_data is None:
        t.notes.append("Bảng không có ô số.")
        return t
    header_rows = rows[:first_data]
    t.header_rows = len(header_rows)
    data_idx = list(range(first_data, len(grid)))
    num_cells = [c for i in data_idx for c in grid[i] if c.number is not None or c.missing]
    widths = [c.bbox[2] - c.bbox[0] for c in num_cells]
    cols = _cluster_x(num_cells, max(6.0, 0.55 * (median(widths) if widths else 20)))
    cols = _drop_std_cols(cols)
    col_span = [(min(c.bbox[0] for c in g), max(c.bbox[2] for c in g)) for g in cols]
    col_of = {id(c): k for k, g in enumerate(cols) for c in g}
    first_num_x = min(s[0] for s in col_span)

    # label columns separated by a narrow gap: find x positions where most data rows start a word
    lab_words = [[w for c in grid[i] for w in c.words if (w.bbox[0] + w.bbox[2]) / 2 < first_num_x]
                 for i in data_idx if is_data(grid[i])]
    starts = sorted(w.bbox[0] for ws in lab_words for k, w in enumerate(ws) if k > 0
                    and w.bbox[0] - ws[k - 1].bbox[2] > 0.8)
    cuts, run = [], []
    need = max(2, 0.6 * len(lab_words))
    for x in starts + [1e9]:
        if run and x - run[0] > 2.5:
            if len(run) >= need:
                cuts.append(median(run))
            run = []
        run.append(x)
    if cuts:
        grid = [_cells(r, gap, tuple(cuts)) if i >= first_data else grid[i] for i, r in enumerate(rows)]
        num_cells = [c for i in data_idx for c in grid[i] if c.number is not None or c.missing]
        cols = _drop_std_cols(_cluster_x(num_cells, max(6.0, 0.55 * (median(widths) if widths else 20))))
        col_span = [(min(c.bbox[0] for c in g), max(c.bbox[2] for c in g)) for g in cols]
        col_of = {id(c): k for k, g in enumerate(cols) for c in g}
        first_num_x = min(s[0] for s in col_span)
    # a leftmost column of distinct integers ("K", "n", "#", "Memory Size": 1 2 3 ...) with no label column beside
    # it keys the rows: it is the row label, not data
    key_k = _key_columns(cols, [grid[i] for i in data_idx if is_data(grid[i])], first_num_x)
    if key_k:
        for k in key_k:
            for c in cols[k]:
                c.number = None
        num_cells = [c for i in data_idx for c in grid[i] if c.number is not None or c.missing]
        cols = [g for k, g in enumerate(cols) if k not in key_k]
        col_span = [(min(c.bbox[0] for c in g), max(c.bbox[2] for c in g)) for g in cols]
        col_of = {id(c): k for k, g in enumerate(cols) for c in g}
        first_num_x = min(s[0] for s in col_span)
    label_right = max([c.bbox[2] for i in data_idx for c in grid[i] if c.number is None and not c.missing
                       and (c.bbox[0] + c.bbox[2]) / 2 < first_num_x] or [first_num_x - 4])

    # header: every header word goes to the number column it sits over; words between columns form spanning
    # headers shared by all the columns they cover; words left of the numbers name the label columns
    col_header: list[list[str]] = [[] for _ in cols]
    label_hdr_cells: list[Cell] = []
    partner = _pair_partners(cols)                        # "f1/acc" printed over both halves of "80.9/77.7"
    for h_i, hr in enumerate(header_rows):
        row_parts: dict[int, list[str]] = {}
        direct: dict[int, str] = {}
        for cell in _cells(hr, gap):
            pieces: list[tuple] = []
            for w in cell.words:
                xc = (w.bbox[0] + w.bbox[2]) / 2
                k = next((j for j, (x0, x1) in enumerate(col_span) if x0 - 1 <= xc <= x1 + 1), None)
                if k is None and xc < label_right + 2:
                    k = "L"
                if pieces and pieces[-1][0] == k:
                    pieces[-1][1].append(w)
                else:
                    pieces.append((k, [w]))
            for k, ws in pieces:
                text = " ".join(w.text for w in ws).strip()
                if k == "L":
                    label_hdr_cells.append(Cell(text, _union([w.bbox for w in ws]), ws))
                elif k is not None:
                    for j in (k, partner[k]) if k in partner else (k,):
                        row_parts.setdefault(j, []).append(text)
                        direct[j] = text
                else:                                     # between columns: spanning header, or the nearest column
                    x0, x1 = min(w.bbox[0] for w in ws), max(w.bbox[2] for w in ws)
                    over = [j for j, (a0, a1) in enumerate(col_span) if _overlap(a0 - 6, a1 + 6, x0, x1) > 0]
                    if not over:
                        xc = (x0 + x1) / 2
                        over = [min(range(len(col_span)), key=lambda j: abs((col_span[j][0] + col_span[j][1]) / 2 - xc))]
                    over = sorted(set(over) | {partner[j] for j in over if j in partner})
                    for j in over:
                        row_parts.setdefault(j, []).append(text)
        # "Cora" centred over "2C 6C 12C" lands on the middle column only: a group label of an upper header row
        # spans the columns between the midpoints to its neighbours, when the rows below split it further
        if h_i < len(header_rows) - 1 and 2 <= len(direct) < len(cols) and len(row_parts) == len(direct):
            ks = sorted(direct)
            xc = [(col_span[k][0] + col_span[k][1]) / 2 for k in ks]
            steps = [xc[i + 1] - xc[i] for i in range(len(xc) - 1)]
            if steps and max(steps) <= 1.6 * min(steps):      # evenly spaced groups only
                half = min(steps) / 2
                for j, (a0, a1) in enumerate(col_span):
                    if j in row_parts:
                        continue
                    c = (a0 + a1) / 2
                    i = min(range(len(ks)), key=lambda i: abs(xc[i] - c))
                    if abs(xc[i] - c) < half:
                        row_parts[j] = [direct[ks[i]]]
        for k, parts in row_parts.items():
            col_header[k].append(" ".join(parts))
    _split_pair_headers(cols, col_header)

    label_cells = [(i, c) for i in data_idx for c in grid[i] if c.number is None and not c.missing
                   and (c.bbox[0] + c.bbox[2]) / 2 < first_num_x]
    lcols = _merge_intervals([c for _, c in label_cells]) if label_cells else []
    lspan = [(min(c.bbox[0] for c in g), max(c.bbox[2] for c in g)) for g in lcols]
    lcol_of = {id(c): k for k, g in enumerate(lcols) for c in g}
    lheader = []
    for k, (x0, x1) in enumerate(lspan):
        hs = [c.text for c in label_hdr_cells if _overlap(c.bbox[0], c.bbox[2], x0 - 3, x1 + 3) > 0]
        lheader.append(" ".join(hs).strip())

    # ablation tables: columns of ✓/✗ marks say which components a row uses; they name the row, they are not data
    flag_k = {k for k, g in enumerate(cols) if all(c.text.replace(" ", "") in FLAG_MARKS for c in g)
              and any(c.text.startswith(CHECKED) for c in g) and col_header[k]}
    if flag_k and len(flag_k) < len(cols):           # row names may sit over the mark columns ("Additive", "GCN")
        first_num_x = min(s[0] for k, s in enumerate(col_span) if k not in flag_k)
        label_cells_x = [c for i in data_idx for c in grid[i] if c.number is None and not c.missing
                         and (c.bbox[0] + c.bbox[2]) / 2 < first_num_x]
        lcols = _merge_intervals(label_cells_x) if label_cells_x else []
        lspan = [(min(c.bbox[0] for c in g), max(c.bbox[2] for c in g)) for g in lcols]
        lcol_of = {id(c): k for k, g in enumerate(lcols) for c in g}
        lheader = [" ".join(c.text for c in label_hdr_cells if _overlap(c.bbox[0], c.bbox[2], x0 - 3, x1 + 3) > 0
                            and not any(_overlap(c.bbox[0], c.bbox[2], *col_span[k]) > 0 for k in flag_k)).strip()
                   for x0, x1 in lspan]

    rules = horizontal_rules(pdf_page, box)

    def segment(y):
        return sum(1 for r in rules if r < y)

    data_rows, label_rows = [], []
    for i in data_idx:
        cs = grid[i]
        nums = [c for c in cs if (c.number is not None or c.missing) and id(c) in col_of and col_of[id(c)] not in flag_k]
        labels = [c for c in cs if id(c) in lcol_of]
        flags = {}
        for c in cs:                                    # "✓✓" printed as one word covers two mark columns
            if flag_k and c.text.replace(" ", "") and set(c.text.replace(" ", "")) <= set("".join(FLAG_MARKS)):
                for k in flag_k:
                    if _overlap(c.bbox[0] - 1, c.bbox[2] + 1, *col_span[k]) > 0:
                        flags[k] = c.text.startswith(CHECKED)
        if nums:
            data_rows.append({"i": i, "y": centers[i], "nums": nums, "labels": labels, "flags": flags})
        elif labels:
            label_rows.append({"i": i, "y": centers[i], "labels": labels})
    if not data_rows:
        t.notes.append("Bảng không có ô số.")
        return t
    n_l = len(lcols)
    filled0 = sum(1 for r in data_rows if any(lcol_of[id(c)] == 0 for c in r["labels"])) if n_l else 0
    group_col = 0 if n_l >= 2 and (filled0 < 0.6 * len(data_rows) or GROUP_HDR_RE.match(lheader[0] or "")) else None
    groups = []
    for g in label_rows:
        text = " ".join(c.text for c in g["labels"]).strip()
        col = lcol_of[id(g["labels"][0])]
        above = [r for r in data_rows if r["i"] < g["i"]]
        wrapped = above and g["y"] - above[-1]["y"] < 1.7 * hmed and col != group_col and \
            (text[:1] in "([" or text[:1].islower() or text.lower().startswith(("w/", "with ", "+")))
        if wrapped:                                       # second line of the label above
            above[-1]["labels"] = above[-1]["labels"] + g["labels"]
            continue
        groups.append({"y": g["y"], "seg": segment(g["y"]), "text": text, "col": col, "row": False})
    if group_col == 0:
        for r in data_rows:
            g0 = [c for c in r["labels"] if lcol_of[id(c)] == 0]
            if g0:
                groups.append({"y": r["y"], "seg": segment(r["y"]), "text": " ".join(c.text for c in g0), "col": 0,
                               "row": True})
                r["labels"] = [c for c in r["labels"] if lcol_of[id(c)] != 0]
    groups.sort(key=lambda g: g["y"])
    own = [g for g in groups if not g["row"]]
    centred = group_col == 0 and bool(own) and not any(g["row"] for g in groups) \
        and data_rows[0]["y"] < own[0]["y"] - 0.5 * hmed

    def groups_for(r):
        out = []
        for col in sorted({g["col"] for g in groups}):
            gs = [g for g in groups if g["col"] == col]
            same = [g for g in gs if g["seg"] == segment(r["y"])]
            if rules and same and (centred or len(same) == 1):
                pick = min(same, key=lambda g: abs(g["y"] - r["y"]))
            elif centred:
                pick = min(gs, key=lambda g: abs(g["y"] - r["y"]))
            else:
                above = [g for g in gs if g["y"] <= r["y"] + 1]
                pick = above[-1] if above else None
            if pick:
                out.append(pick["text"])
        return out

    ghead = [lheader[0]] if group_col == 0 and lheader and lheader[0] else []
    for r in data_rows:
        parts = []
        for c in sorted(r["labels"], key=lambda c: c.bbox[0]):
            k = lcol_of[id(c)]
            hdr = lheader[k] if k < len(lheader) else ""
            if parts and parts[-1][0] == k:
                parts[-1] = (k, hdr, parts[-1][2] + " " + c.text)
            else:
                parts.append((k, hdr, c.text))
        if flag_k:                                      # "OT-ODE ✓ Alignment ✓" -> "with OT-ODE, Alignment"
            on = [col_header[k][-1] for k in sorted(flag_k) if r["flags"].get(k)]
            off = [col_header[k][-1] for k in sorted(flag_k) if k in r["flags"] and not r["flags"][k]]
            if on or off:
                parts.append((-1, "components", ("with " + ", ".join(on) if on else "")
                              + ("; " if on and off else "") + ("without " + ", ".join(off) if off else "")))
        label = " ".join(p[2] for p in parts).strip()
        row_text = " ".join(c.joined or c.text for c in grid[r["i"]] if c.pair != 1)
        lab_hdr = " / ".join(dict.fromkeys(h for k, h in enumerate(lheader) if h and k != group_col))
        for c in r["nums"]:
            if c.number is None:
                continue
            k = col_of[id(c)]
            tc = TableCell(c.number, c.text, [round(v, 2) for v in c.bbox], r["i"], k, label, groups_for(r), ghead,
                           lab_hdr, col_header[k], row_text)
            tc.label_parts = [(h, txt) for _, h, txt in parts]
            t.cells.append(tc)
    t.n_rows, t.n_cols = len(data_rows), len(cols)
    if not any(col_header):
        t.notes.append("Không tìm thấy dòng tiêu đề cột.")
    return t


def build_tables(paper: dict, words: dict[int, list[Word]], pdf_path: str | None = None) -> list[Table]:
    regions = table_regions({**paper, "_words_by_page": words})
    if not regions:
        return []
    doc = None
    if pdf_path:
        try:
            import fitz

            doc = fitz.open(pdf_path)
        except Exception:
            doc = None
    out = []
    seen = Counter()
    try:
        for rg in regions:
            page = doc[rg["page"] - 1] if doc is not None and rg["page"] <= doc.page_count else None
            t = build_table(rg, words.get(rg["page"], []), page)
            if t is None:
                continue
            seen[t.table_id] += 1
            if seen[t.table_id] > 1:                      # two captions with the same number
                t.table_id += f"-{seen[t.table_id]}"
            out.append(t)
    finally:
        if doc is not None:
            doc.close()
    return out
