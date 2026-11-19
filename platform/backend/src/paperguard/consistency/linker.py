"""Claim ↔ table-cell linker (learned). For a value in a sentence it scores which table cell the sentence reports.

The sentence is shown with the value masked, the cell by its context only (table label, caption, row label, column
header, group), never by its value: the model decides "this sentence talks about this cell" from words alone, so a
misprinted value links to its cell exactly like a correct one. A NULL candidate stands for "no cell of this paper".
Trained on distant labels (research/claim_linker): a sentence value equal to exactly one cell of the paper is linked
to that cell; a value close to no cell is linked to NULL.

The candidate generation and the text formats below are shared by training and inference; change them only together
with a retrain.
"""
from __future__ import annotations

import math
import os
import re
from pathlib import Path

from .numbers import Number, find_numbers, is_year

MASK = "[MASK]"
NULL_TEXT = "no table cell"
MAX_CANDS = 48
SKIP_SECTIONS = ("related_work", "references", "back")
REF_BEFORE = re.compile(r"(?:Tables?|Tabs?\.|Figs?\.|Figures?|Eqs?\.|Equations?|Sections?|Sects?\.|Secs?\.|§|Theorems?|"
                        r"Lemmas?|Corollary|Prop\.|Proposition|Definition|Def\.|Remark|Appendix|App\.|Alg\.|Algorithm|"
                        r"Lines?|Steps?|Chapters?|Ch\.|Example|Assumption|Property|\[)\s*$", re.I)
# "Sect. 4.1, 4.2 and 4.3": later numbers of a list that started after a reference word
REF_LIST = re.compile(r"(?:Sects?\.|Sections?|Secs?\.|§|Figs?\.|Tables?|Eqs?\.)\s*[\d.]+(?:\s*(?:,|and|&)\s*[\d.]+)*\s*(?:,|and|&)\s*$", re.I)


def eligible_values(text: str) -> list[tuple[int, int, Number]]:
    """Sentence values the linker looks at: reported results (decimals or %), not years, not parts of names."""
    from . import anchor
    nums = find_numbers(text)
    if len(nums) > 8:
        return []                                    # a run of numbers is a flattened table, not prose
    out = []
    for s, e, n in nums:
        if n.sign != "+" and (anchor.RELATIVE.search(text[max(0, s - 40):s]) or
                              anchor.RELATIVE_AFTER.match(anchor.LIST_TAIL.sub("", text[e:e + 70], count=1)[:40])):
            continue                                 # "improves by 3.0%", "5.9% higher": a change, not a cell level
        if s > 0 and (text[s - 1].isalpha() or text[s - 1] in "-_@"):
            continue                                 # ResNet-50, R@100
        if is_year(n) or REF_BEFORE.search(text[max(0, s - 12):s]) or REF_LIST.search(text[max(0, s - 60):s]):
            continue
        if n.decimals == 0 and "%" not in (n.unit or ""):
            continue                                 # counts and settings
        if n.std or n.bound:
            continue
        out.append((s, e, n))
    return out


def _ratio_ok(a: float, b: float) -> float | None:
    """|log ratio| between two values on the closest of the fraction/percent scales, None when far apart."""
    best = None
    for f in (1.0, 100.0, 0.01):
        bv = b * f
        if a == 0 or bv == 0 or (a > 0) != (bv > 0):
            continue
        r = abs(math.log(abs(a) / abs(bv)))
        if r <= math.log(3) and (best is None or r < best):
            best = r
    return best


def candidate_cells(n: Number, tables) -> list[tuple[object, object]]:
    """(table, cell) the value may report: same kind (change vs level), same scale; the closest values first."""
    rel = n.sign == "+"
    out = []
    for t in tables:
        for c in t.cells:
            v = c.value
            if v is None or (v.sign == "+") != rel:
                continue
            if v.decimals == 0 and "%" not in (v.unit or "") and n.decimals > 0:
                continue                             # an integer cell (count, setting) is not a reported decimal
            r = _ratio_ok(n.value, v.value)
            if r is None:
                continue
            out.append((r, t, c))
    out.sort(key=lambda x: x[0])
    return [(t, c) for _, t, c in out[:MAX_CANDS]]


def query_text(text: str, s: int, e: int) -> str:
    return (text[:s] + MASK + text[e:]).strip()


def cell_text(t, c, expand=None) -> str:
    """Context of a cell, without its value. `expand(text)` may add the paper's abbreviations / own-method name."""
    row = c.row_label or ""
    parts = [txt for _, txt in (c.label_parts or []) if txt]
    if len(parts) >= 2:
        row = " | ".join(parts)
    col = " > ".join(h for h in (c.col_header or []) if h)
    grp = " > ".join(c.groups or [])
    cap = re.sub(r"\s+", " ", t.caption or "")[:220]
    txt = f"{t.label}. row: {row}. column: {col}." + (f" group: {grp}." if grp else "") + f" caption: {cap}"
    return expand(txt) if expand else txt


def paper_expander(sents):
    """Adds the paper's abbreviations ("ARR" -> "Annualized Rate of Return") and, on an "Ours" row, the paper's
    own method names to a cell text."""
    from . import anchor
    abbr = anchor.abbreviations(sents)
    own = sorted(anchor.own_method_raw(sents))

    def expand(txt: str) -> str:
        out = anchor._expand(txt, abbr)
        if own and re.search(r"row: [^.]*\b(?:ours?|proposed)\b", txt, re.I):
            out += " ours: " + ", ".join(own)
        return out
    return expand


def in_table_area(sent, s: int, e: int, tables) -> bool:
    """The value's word lies inside a table box or a caption/figure/table block (a table note, not prose)."""
    ws = [w for a, b, w in sent.spans if a < e and b > s]
    for w in ws:
        if w.label in ("table", "figure", "caption", "equation"):
            return True
        cx, cy = (w.bbox[0] + w.bbox[2]) / 2, (w.bbox[1] + w.bbox[3]) / 2
        if any(t.page == w.page and t.bbox[0] - 2 <= cx <= t.bbox[2] + 2 and t.bbox[1] - 2 <= cy <= t.bbox[3] + 2
               for t in tables):
            return True
    return False


def page_prior(p_null: float, ps: list[float], tables: list, page: int, w: float) -> tuple[float, list[float]]:
    """Re-weight the cell probabilities by exp(-w * min(|page of the table - page of the sentence|, 4)) and
    renormalise with the NULL probability. Papers print a table where they discuss it."""
    if page is None:
        return p_null, ps
    q = [p * math.exp(-w * min(abs(t.page - page), 4)) if getattr(t, "page", None) is not None else p * math.exp(-2 * w)
         for p, t in zip(ps, tables)]
    z = p_null + sum(q)
    return (p_null / z, [x / z for x in q]) if z > 0 else (p_null, ps)


class Linker:
    """Lazy wrapper around the fine-tuned cross-encoder. score(query, [cell texts]) -> (p_null, [p_cell])."""

    def __init__(self, model_dir: str | Path, device: str | None = None):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        self.torch = torch
        self.dir = Path(model_dir)
        self.tok = AutoTokenizer.from_pretrained(self.dir)
        self.model = AutoModelForSequenceClassification.from_pretrained(self.dir)
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model.to(self.device).eval()
        if self.device == "cuda":
            self.model.half()
        cfg = {}
        p = self.dir / "linker_config.json"
        if p.exists():
            import json
            cfg = json.loads(p.read_text(encoding="utf-8"))
        self.max_len = int(cfg.get("max_len", 256))
        self.p_link = float(cfg.get("p_link", 0.85))
        self.margin = float(cfg.get("margin", 0.5))
        # page prior (research/ttg/runs/rerank_ctx): 0 = off. Calibrate with the model's thresholds before turning on.
        self.page_weight = float(cfg.get("page_weight", 0.0))

    def score(self, query: str, cells: list[str]) -> tuple[float, list[float]]:
        torch = self.torch
        texts = [NULL_TEXT] + cells
        logits = []
        with torch.no_grad():
            for k in range(0, len(texts), 64):
                enc = self.tok([query] * len(texts[k:k + 64]), texts[k:k + 64], truncation="longest_first",
                               max_length=self.max_len, padding=True, return_tensors="pt").to(self.device)
                logits.append(self.model(**enc).logits[:, 0].float().cpu())
        p = torch.softmax(torch.cat(logits), 0).tolist()
        return p[0], p[1:]


def linker_claims(tables, sents, agree, lk: "Linker", covered: set) -> tuple[list[dict], list[dict], "Counter"]:
    """Text claims pinned by the learned linker, for sentence values the table-anchored rules left alone
    (`covered` = {(block, (start, end))} already claimed). A value is pinned when the linker puts most of its
    probability on one cell; a mismatch then becomes a claim at review level (never a contradiction on its own),
    and only when no cell holding the value itself gets a real share of the probability."""
    from collections import Counter

    from . import anchor
    from .numbers import typo_reason
    skipped = Counter()
    texts, cells = [], []
    if not tables:
        return texts, cells, skipped
    expand = paper_expander(sents)
    for sent in sents:
        if sent.section_kind in SKIP_SECTIONS:
            continue
        text = sent.text
        found = []
        for s, e, n in eligible_values(text):
            if (sent.block, (s, e)) in covered or in_table_area(sent, s, e, tables):
                continue
            cands = candidate_cells(n, tables)
            if not cands:
                continue
            p_null, ps = lk.score(query_text(text, s, e), [cell_text(t, c, expand) for t, c in cands])
            if getattr(lk, "page_weight", 0.0):
                p_null, ps = page_prior(p_null, ps, [t for t, _ in cands], sent.page, lk.page_weight)
            k = max(range(len(ps)), key=lambda i: ps[i])
            p = ps[k]
            second = max([p_null] + [q for i, q in enumerate(ps) if i != k])
            t, c = cands[k]
            p_agree = sum(q for (tt, cc), q in zip(cands, ps) if agree(n, cc.value))
            if TRACE is not None:
                TRACE.append({"page": sent.page, "text": text, "value": text[s:e], "cell": c.text, "table": t.label,
                              "row": c.row_label, "col": " / ".join(c.col_header or []), "p": p, "second": second,
                              "p_null": p_null, "p_agree": p_agree, "agrees": bool(agree(n, c.value))})
            if agree(n, c.value):
                if p >= 0.5:
                    found.append((s, e, n, t, c, p, "match"))
                    skipped["linker:match"] += 1
                continue
            if p < lk.p_link or p - second < lk.margin:
                skipped["linker:unsure"] += 1
                continue
            if p_agree >= 0.05:
                skipped["linker:value_elsewhere"] += 1     # a cell holding the value itself is also plausible
                continue
            found.append((s, e, n, t, c, p, "mismatch"))
        # several values of one sentence on one cell: a list the linker cannot split; keep the matches only
        per_cell = Counter(id(f[4]) for f in found)
        for s, e, n, t, c, p, verdict in found:
            if verdict != "match" and per_cell[id(c)] > 1:
                skipped["linker:list_ambiguous"] += 1
                continue
            name = anchor._name_of(c.row_label or "")[0] or (c.row_label or "")
            header = next((h for h in reversed(c.col_header or []) if len(re.findall(r"[A-Za-z]", h)) >= 2),
                          c.col_header[-1] if c.col_header else "")
            cell = anchor._cell_claim(t, c, name, header)
            boxes = sent.boxes(s, e)
            page, bbox = boxes[0] if boxes else (sent.page, None)
            reason = (f"Mô hình nối câu–bảng (linker) chọn {t.label}, hàng “{c.row_label}”, cột “{header}”"
                      + (f" / “{' / '.join(c.groups)}”" if c.groups else "") + f" với xác suất {p:.2f}")
            if verdict != "match" and typo_reason(n, c.value):
                reason += "; hai số chỉ lệch kiểu gõ nhầm"
            claim = {
                "record_kind": "text", "source": "linker", "page": page, "bbox": bbox, "boxes": boxes,
                "value_text": text[s:e], "_num": n, "percent_context": False,
                "section_kind": sent.section_kind, "section_title": sent.section_title,
                "evidence": text.strip(), "evidence_span": [s, e], "block": sent.block,
                "markers": {"bound": None, "aggregate": None}, "table_ref": t.table_id,
                "metric": dict(cell["metric"]), "model": dict(cell["model"], how="linker"),
                "dataset": dict(cell["dataset"]) if cell["dataset"] else None, "dataset_multi": False,
                "split": None, "conf": round(0.6 * p, 3), "role": "absolute_result", "conditions": [],
                "caveats": ["Ô bảng do mô hình linker chọn từ ngữ cảnh câu"],
                "_pinned": cell, "_pinned_src": c, "_pin_reason": reason, "_force_b": True,
                "_verdict": "match" if verdict == "match" else "linker", "_link_p": round(p, 4),
            }
            texts.append(claim)
            cells.append(cell)
    return texts, cells, skipped


TRACE: list | None = None       # set to a list to record every linker decision (threshold sweeps)
_LINKER: dict = {}


def default_dir() -> Path | None:
    d = os.environ.get("PAPERGUARD_LINKER_DIR")
    if d:
        return Path(d)
    p = Path(__file__).resolve().parents[3] / "models" / "claim_linker"
    return p if (p / "config.json").exists() else None


def get_linker() -> Linker | None:
    """The linker when a model is installed (env PAPERGUARD_LINKER_DIR or backend/models/claim_linker), else None."""
    if "m" not in _LINKER:
        d = default_dir()
        try:
            _LINKER["m"] = Linker(d) if d and (Path(d) / "config.json").exists() else None
        except Exception:                            # no torch / broken model: the rules still run
            _LINKER["m"] = None
    return _LINKER["m"]
