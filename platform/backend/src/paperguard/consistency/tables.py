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

MISSING_RE = re.compile(r"^(?:-|–|—|n/?a|N/?A|×|✗|✓|/)$")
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
    if not t or not CELL_NUM_RE.match(t) or not re.search(r"\d", t) or t.startswith("["):
        return None                                       # "[12]" is a citation, not a value
    n = parse_number(t.rstrip(MARKS))
    return n


def table_regions(paper: dict) -> list[dict]:
    """Table captions with the page area of their table (all object parts linked to the caption)."""
    out = []
    objs = paper.get("objects", [])
    for cap in paper.get("captions", []):
        if cap.get("kind") != "table":
            continue
        parts = [o for o in objs if o.get("caption") == cap["id"] and o["page"] == cap["page"]]
        if not parts:
            continue
        box = _union([o["bbox"] for o in parts])
        out.append({"caption": cap, "page": cap["page"], "bbox": box})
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
    return _is_number_cell(t) is not None or bool(MISSING_RE.match(t.strip()))


def _cells(row: list[Word], gap: float, cuts: tuple = ()) -> list[Cell]:
    cells: list[list[Word]] = []
    for w in row:
        if cells:
            prev = cells[-1][-1]
            g = w.bbox[0] - prev.bbox[2]
            if g > 0.8 and any(abs(w.bbox[0] - x) <= 2.5 for x in cuts):
                cells.append([w])                         # a column every row starts at: split even on a small gap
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
        out.append(c)
    return out


def _cluster_x(cells: list[Cell], tol: float) -> list[list[Cell]]:
    cs = sorted(cells, key=lambda c: c.xc)
    groups: list[list[Cell]] = []
    for c in cs:
        if groups and c.xc - groups[-1][-1].xc <= tol:
            groups[-1].append(c)
        else:
            groups.append([c])
    return groups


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
    if first_data is None:
        t.notes.append("Bảng không có ô số.")
        return t
    header_rows = rows[:first_data]
    t.header_rows = len(header_rows)
    data_idx = list(range(first_data, len(grid)))
    num_cells = [c for i in data_idx for c in grid[i] if c.number is not None or c.missing]
    widths = [c.bbox[2] - c.bbox[0] for c in num_cells]
    cols = _cluster_x(num_cells, max(6.0, 0.55 * (median(widths) if widths else 20)))
    cols = [g for g in cols if len(g) >= 1]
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
        cols = _cluster_x(num_cells, max(6.0, 0.55 * (median(widths) if widths else 20)))
        col_span = [(min(c.bbox[0] for c in g), max(c.bbox[2] for c in g)) for g in cols]
        col_of = {id(c): k for k, g in enumerate(cols) for c in g}
        first_num_x = min(s[0] for s in col_span)
    label_right = max([c.bbox[2] for i in data_idx for c in grid[i] if c.number is None and not c.missing
                       and (c.bbox[0] + c.bbox[2]) / 2 < first_num_x] or [first_num_x - 4])

    # header: every header word goes to the number column it sits over; words between columns form spanning
    # headers shared by all the columns they cover; words left of the numbers name the label columns
    col_header: list[list[str]] = [[] for _ in cols]
    label_hdr_cells: list[Cell] = []
    for hr in header_rows:
        row_parts: dict[int, list[str]] = {}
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
                    row_parts.setdefault(k, []).append(text)
                else:                                     # between columns: spanning header, or the nearest column
                    x0, x1 = min(w.bbox[0] for w in ws), max(w.bbox[2] for w in ws)
                    over = [j for j, (a0, a1) in enumerate(col_span) if _overlap(a0 - 6, a1 + 6, x0, x1) > 0]
                    if not over:
                        xc = (x0 + x1) / 2
                        over = [min(range(len(col_span)), key=lambda j: abs((col_span[j][0] + col_span[j][1]) / 2 - xc))]
                    for j in over:
                        row_parts.setdefault(j, []).append(text)
        for k, parts in row_parts.items():
            col_header[k].append(" ".join(parts))

    label_cells = [(i, c) for i in data_idx for c in grid[i] if c.number is None and not c.missing
                   and (c.bbox[0] + c.bbox[2]) / 2 < first_num_x]
    lcols = _merge_intervals([c for _, c in label_cells]) if label_cells else []
    lspan = [(min(c.bbox[0] for c in g), max(c.bbox[2] for c in g)) for g in lcols]
    lcol_of = {id(c): k for k, g in enumerate(lcols) for c in g}
    lheader = []
    for k, (x0, x1) in enumerate(lspan):
        hs = [c.text for c in label_hdr_cells if _overlap(c.bbox[0], c.bbox[2], x0 - 3, x1 + 3) > 0]
        lheader.append(" ".join(hs).strip())

    rules = horizontal_rules(pdf_page, box)

    def segment(y):
        return sum(1 for r in rules if r < y)

    data_rows, label_rows = [], []
    for i in data_idx:
        cs = grid[i]
        nums = [c for c in cs if (c.number is not None or c.missing) and id(c) in col_of]
        labels = [c for c in cs if id(c) in lcol_of]
        if nums:
            data_rows.append({"i": i, "y": centers[i], "nums": nums, "labels": labels})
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
        label = " ".join(p[2] for p in parts).strip()
        row_text = " ".join(c.text for c in grid[r["i"]])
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
    regions = table_regions(paper)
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
