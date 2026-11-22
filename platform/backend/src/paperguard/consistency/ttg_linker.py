"""TTG cell ranker (learned, value-blind) + context re-ranking + value decision, for sentence values the rules left.

Research: research/ttg (dataset TTG_v1, training train_ce2.py on Kaggle, study research/ttg/runs/rerank_ctx).
  1. Every numeric cell of the paper is described without its value (cells_v2 text: row, column, model / variant /
     dataset / metric / condition, table label, other column names, caption). The sentence is shown with the value
     masked as [NUM] (and the previous sentence). A SciBERT cross-encoder scores (sentence, cell) pairs.
  2. Re-ranking: per-sentence z-score of the logits + w . features
       page    -min(|page of the table - page of the sentence|, 4)
       ours    the row names the proposed method and the text says "our" / "we" / "proposed"
       colext  the cell holds the largest or smallest value of its column
       rowlex  a word of the row label is in the sentence or the previous one
       collex  a word of the column path is there
     The weights come from the model's ttg_config.json (tuned on dev_natural).
  3. Decision on the top K cells:
       SUPPORTED     a top-K cell agrees with the value -> a match on that cell;
       CONTRADICTION a format-compatible cell in the top max_rank (score within max_margin of the best) looks like a
                     typo of the value (numbers.typo_reason) -> a pinned claim at review level (tier B);
       otherwise nothing. Value-elsewhere ("table" mode): a contradiction is dropped when another cell of the same
       table holds the value, and kept at review level when only another table does.
Measured on cached scores (research/ttg/runs/rerank_ctx/README.md): excluded_v2 link@1 0.295 -> 0.372, injected
misprints caught on the right cell 0.40 -> 0.53; test_natural (run once) link@1 0.18 -> 0.22, caught 0.30 -> 0.42.

The text formats below must stay identical to research/ttg/build_pairs.py + build_cells_v2.py (the training data);
change them only together with a retrain. The model lives in backend/models/ttg_ranker (git-ignored) or
$PAPERGUARD_TTG_DIR, with ttg_config.json next to the weights.
"""
from __future__ import annotations

import json
import math
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

from .numbers import Number, typo_reason

SKIP_SECTIONS = {"related_work", "references", "back"}
SETTING_BEFORE = re.compile(r"(?:momentum|learning\s+rate|lr|weight\s+decay|decay|dropout|batch\s+size|temperature|"
                            r"threshold|margin|beta\d?|alpha|lambda|epsilon|warm-?up|ratio\s+of|set\s+(?:to|as)|"
                            r"=|Sect\.?|Section|Fig\.?|Figure|Eq\.?|Equation|Algorithm|line|Appendix)\s*(?:of|is|to|as)?\s*$", re.I)
SETTING_AFTER = re.compile(r"\s*(?:epochs?|iterations?|steps?|layers?|heads?|GB|MB|K|M|images|samples|"
                           r"classes|frames|pixels|px|ms|seconds?|hours?|GPUs?|TOPS)", re.I)
FIELDS = ("model", "variant", "dataset", "metric", "condition")
TOK = re.compile(r"[a-z][a-z0-9\-]+")
STOP = set("the and for with our are was were that this from than all its which on of in to by as at is be or an a".split())
WE = re.compile(r"\b(?:our|ours|we|proposed)\b", re.I)


# ------------------------------------------------------------------ texts (= research/ttg training formats)
def unit_of(n: Number) -> str:
    return "%" if "%" in (n.unit or "") else ""


def mask(text: str, s: int, e: int, n: Number) -> str:
    return text[:s] + "[NUM]" + unit_of(n) + text[e:]


def query(text: str, prev: str) -> str:
    prev = (prev or "")[-300:]
    return (prev + " [SEP] " if prev else "") + text


def cell_texts(tables, facts: dict, proposed: list, dataset_names: list) -> dict:
    """(table_id, row, col) -> cells_v2 text, for every numeric cell (build_pairs.serialize + build_cells_v2)."""
    from .vocab import OURS_LABEL_RE
    names = sorted((n for n in dataset_names if n), key=len, reverse=True)
    name_re = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(re.escape(n) for n in names) + r")(?![A-Za-z0-9])") if names else None
    pat_re = re.compile(r"\bon (?:the )?([A-Z][\w\-+.]{2,30})(?: (?:dataset|benchmark|test set|val(?:idation)? set))")
    caps = {t.table_id: t.caption or "" for t in tables}
    by_table = defaultdict(list)
    for key, f in facts.items():
        by_table[f.table_id].append(f)
    row_label, table_cols = {}, {}
    for tid, fs in by_table.items():
        rows = {}
        for f in fs:
            lab = " › ".join(p for p in f.row_path if p and p.strip())
            if lab:
                rows[f.row] = lab
        row_label[tid] = rows
        seen, cols = set(), []
        for f in sorted(fs, key=lambda f: f.col):
            lab = " › ".join(p for p in f.col_path if p and p.strip())
            if lab and lab not in seen:
                seen.add(lab)
                cols.append(lab[:30])
        table_cols[tid] = cols[:6]
    out = {}
    for key, f in facts.items():
        caption = caps.get(f.table_id, "")[:160]
        v1_row = " › ".join(p for p in f.row_path if p)
        ours = f" (proposed method: {proposed[0]})" if proposed and OURS_LABEL_RE.search(v1_row) else ""
        row = " › ".join(p for p in f.row_path if p and p.strip())
        if not row:
            above = [r for r in row_label[f.table_id] if r < f.row]
            near = row_label[f.table_id][max(above)] if above else ""
            row = f"(unlabeled row {f.row}" + (f"; above: {near[:40]}" if near else "") + ")"
        col = " › ".join(p for p in f.col_path if p and p.strip()) or f"(unlabeled column {f.col})"
        bits = [f"row: {row}{ours}", f"column: {col}"]
        # training read the fields back from the "a | k: v | ..." text: a value is cut at its first "|"
        vals = {k: (getattr(f, k) or "").split("|")[0].strip() for k in FIELDS}
        if not vals["dataset"]:
            hay = " ".join([col, row, caption])
            m = (name_re.search(hay) if name_re else None) or pat_re.search(hay)
            if m:
                vals["dataset"] = m.group(1)
        bits += [f"{k}: {vals[k]}" for k in FIELDS if vals[k]]
        bits.append(f.table_label)
        if table_cols[f.table_id]:
            bits.append("table columns: " + "; ".join(table_cols[f.table_id]))
        bits.append(f"caption: {caption[:120]}")
        out[key] = " | ".join(bits)
    return out


def mentions(sents, covered: set, tables) -> list:
    """(sentence, start, end, Number, prev) of the result-like values the training data was built from."""
    from .claim_frames import sentence_values
    from .linker import in_table_area
    out, prev = [], ""
    for st in sents:
        if st.section_kind in SKIP_SECTIONS:
            prev = st.text
            continue
        toks = st.text.split()
        if len(toks) < 6 or sum(bool(re.fullmatch(r"[\d.,%±()\-–−]+", w)) for w in toks) > 0.3 * len(toks):
            prev = st.text
            continue
        for s, e, n in sentence_values(st.text):
            if SETTING_BEFORE.search(st.text[max(0, s - 40):s]) or SETTING_AFTER.match(st.text[e:e + 20]):
                continue
            if not (n.decimals > 0 or unit_of(n) == "%") or n.bound or n.std:
                continue
            if (st.block, (s, e)) in covered or in_table_area(st, s, e, tables):
                continue
            out.append((st, s, e, n, prev))
        prev = st.text
    return out


def table_like(text: str) -> bool:
    """A table row leaked into the prose (a LaTeX row "A & 2.2 & 0.78", a PDF line of numbers)."""
    toks = text.split()
    return text.count("&") >= 2 or len(toks) < 6 or         sum(bool(re.fullmatch(r"[\d.,%±()\-–−&]+", w)) for w in toks) > 0.3 * len(toks)


def value_first_mentions(sents, covered: set, tables) -> list:
    """The value-first stage reads every decimal or % value of the prose that no earlier stage pinned (no setting or
    dense-sentence filter: a value must then find its cell by value and slots, which settings rarely do)."""
    from .claim_frames import sentence_values
    from .linker import in_table_area
    out, prev = [], ""
    for st in sents:
        if st.section_kind in SKIP_SECTIONS or table_like(st.text):
            prev = st.text
            continue
        for s, e, n in sentence_values(st.text):
            if not (n.decimals > 0 or unit_of(n) == "%") or n.bound or n.std:
                continue
            if (st.block, (s, e)) in covered or in_table_area(st, s, e, tables):
                continue
            out.append((st, s, e, n, prev))
        prev = st.text
    return out


# ------------------------------------------------------------------ model
class Ranker:
    """Lazy wrapper around the fine-tuned cross-encoder: scores(query, [cell texts]) -> [logit]."""

    def __init__(self, model_dir: str | Path, device: str | None = None):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        self.torch = torch
        self.dir = Path(model_dir)
        self.tok = AutoTokenizer.from_pretrained(self.dir)
        self.model = AutoModelForSequenceClassification.from_pretrained(self.dir, num_labels=1)
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model.to(self.device).eval()
        if self.device == "cuda":
            self.model.half()
        cfg = json.loads((self.dir / "ttg_config.json").read_text(encoding="utf-8"))
        self.max_len = int(cfg.get("max_len", 224))
        self.weights = cfg.get("weights", {})
        d = cfg.get("decision", {})
        self.k = int(d.get("k", 5))
        self.max_rank = int(d.get("max_rank", 5))
        self.max_margin = float(d.get("max_margin", 5.0))
        self.elsewhere = d.get("elsewhere", "table")
        self.one_digit = bool(d.get("one_digit", True))
        self.dataset_names = cfg.get("dataset_names", [])

    def scores(self, q: str, cells: list[str], bs: int = 64) -> list[float]:
        out = []
        with self.torch.no_grad():
            for i in range(0, len(cells), bs):
                enc = self.tok([q] * len(cells[i:i + bs]), cells[i:i + bs], truncation="longest_first",
                               max_length=self.max_len, padding=True, return_tensors="pt").to(self.device)
                out += self.model(**enc).logits[:, 0].float().cpu().tolist()
        return out


# ------------------------------------------------------------------ re-ranking + decision
def _toks(s: str) -> set:
    return {t for t in TOK.findall((s or "").lower()) if t not in STOP and len(t) > 2}


def zscore(x: list[float]) -> list[float]:
    mu = sum(x) / len(x)
    sd = (sum((v - mu) ** 2 for v in x) / len(x)) ** 0.5 or 1.0
    return [(v - mu) / sd for v in x]


def column_extremes(tables) -> set:
    """(table_id, row, col) of the cells holding the largest or smallest value of their column (>= 3 values)."""
    out = set()
    for t in tables:
        cols = defaultdict(list)
        for c in t.cells:
            if c.value is not None:
                cols[c.col].append(c)
        for cs in cols.values():
            if len(cs) > 2:
                vs = [c.value.value for c in cs]
                out |= {(t.table_id, c.row, c.col) for c in cs if c.value.value in (max(vs), min(vs))}
    return out


def features(text: str, prev: str, page, keys: list, facts: dict, table_page: dict, ext: set) -> list[tuple]:
    from .vocab import OURS_LABEL_RE
    st = _toks(text) | _toks(prev)
    we = bool(WE.search(text + " " + (prev or "")))
    out = []
    for key in keys:
        f = facts[key]
        tp = table_page.get(f.table_id)
        pg = -min(abs(tp - page), 4) if (tp is not None and page is not None) else -2.0
        rp = f.row_path
        out.append((pg, float(we and bool(OURS_LABEL_RE.search(" ".join(p for p in rp if p)))), float(key in ext),
                    float(bool(rp and rp[-1] and _toks(rp[-1]) & st)), float(bool(_toks(" ".join(f.col_path)) & st))))
    return out


def compatible(n: Number, c: Number) -> bool:
    if n is None or c is None:
        return False
    if ("%" in (n.unit or "")) != ("%" in (c.unit or "")) and n.decimals != c.decimals:
        return True
    return n.decimals == c.decimals


def factor(n: Number, c: Number) -> tuple[int, int]:
    pn, pc = "%" in (n.unit or ""), "%" in (c.unit or "")
    if pn and not pc and c.value <= 1:
        return 1, 100
    if pc and not pn and n.value <= 1:
        return 100, 1
    return 1, 1


def decide(n: Number, ranked: list, num: dict, agree, rk: "Ranker") -> tuple[str, object, str]:
    """ranked = [(key, score)] best first. -> (SUPPORTED | CONTRADICTION | REVIEW | UNLINKED, key, why)."""
    top = ranked[:rk.k]
    for key, _ in top:
        if agree(n, num[key]):
            return "SUPPORTED", key, ""
    best = top[0][1] if top else 0.0
    for r, (key, s) in enumerate(top):
        c = num[key]
        if not compatible(n, c) or r >= rk.max_rank or best - s > rk.max_margin:
            continue
        why = typo_reason(n, c, *factor(n, c)) if rk.one_digit else None
        if why is None and not rk.one_digit:
            from .numbers import near_miss
            why = near_miss(n, c, *factor(n, c))
        if why:
            return "CONTRADICTION", key, why
    return "UNLINKED", None, ""


def elsewhere(n: Number, decision: str, key, num: dict, agree, mode: str) -> str:
    """A flag on a value that is printed in another cell: dropped (same table) or review (other table)."""
    if mode == "off" or decision != "CONTRADICTION":
        return decision
    eq = [k for k, v in num.items() if k != key and agree(n, v)]
    if not eq:
        return decision
    if mode == "paper" or any(k[0] == key[0] for k in eq):
        return "SUPPORTED_ELSEWHERE"
    return "REVIEW"


def ttg_claims(tables, sents, agree, rk: "Ranker", covered: set, proposed: list) -> tuple[list, list, Counter]:
    """Text claims pinned by the TTG ranker for values not in `covered` = {(block, (start, end))}."""
    from . import anchor
    from .cell_facts import build_facts
    skipped = Counter()
    texts, cells = [], []
    if not tables:
        return texts, cells, skipped
    try:
        facts = build_facts(tables, anchor.table_records(tables, None))
    except Exception:                                 # table semantics failed: no facts, the rules still run
        skipped["ttg:no_facts"] += 1
        return texts, cells, skipped
    if not facts:
        return texts, cells, skipped
    keys = list(facts)
    ctext = cell_texts(tables, facts, proposed, rk.dataset_names)
    src = {(t.table_id, c.row, c.col): (t, c) for t in tables for c in t.cells if c.value is not None}
    keys = [k for k in keys if k in src]
    num = {k: src[k][1].value for k in keys}
    table_page = {t.table_id: t.page for t in tables}
    ext = column_extremes(tables)
    w = [float(rk.weights.get(f, 0.0)) for f in ("page", "ours", "colext", "rowlex", "collex")]
    found = []
    if VALUE_FIRST:
        from . import value_first as VF
        from .anchor import abbreviations
        from .cell_facts import sentence_words
        vcells = VF.Cells(keys, facts, src)
        abbr = abbreviations(sents)
        from .numframe import get_numframe
        nf = get_numframe() if USE_NUMFRAME else None
        labeled = [vcells.labeled[k] for k in keys]
    for st, s, e, n, prev in (value_first_mentions(sents, covered, tables) if VALUE_FIRST
                              else mentions(sents, covered, tables)):
        masked = mask(st.text, s, e, n)
        logits = rk.scores(query(masked, prev), [ctext[k] for k in keys])
        fv = features(masked, prev, st.page, keys, facts, table_page, ext)
        sc = [z + sum(a * b for a, b in zip(w, f)) for z, f in zip(zscore(logits), fv)]
        ranked = sorted(zip(keys, sc), key=lambda x: -x[1])
        if VALUE_FIRST:
            rank = [0] * len(keys)
            for r, i in enumerate(sorted(range(len(keys)), key=lambda i: -sc[i])):
                rank[i] = r
            words = sentence_words(st.text, abbr) | (sentence_words(prev, abbr) if prev else set())
            frame = nf.predict(prev, st.text, s, e) if nf is not None else None
            slot, nslot = vcells.slots(words, st.text, prev, frame)
            ag, ty = vcells.masks(n, VF.is_gain(st.text, s, e), agree)
            d, i = VF.decide(n, sc, rank, slot, nslot, ag, ty, labeled, rk.k, rk.max_rank, rk.max_margin)
            key = keys[i] if i is not None else None
            why = typo_reason(n, num[key], *factor(n, num[key])) if d == "CONTRADICTION" else ""
            d = d or "UNLINKED"
            skipped[f"ttg:vf_{d.lower()}"] += 1
            if d != "UNLINKED":
                found.append((st, s, e, n, key, d, why))
            continue
        d, key, why = decide(n, ranked, num, agree, rk)
        if d == "CONTRADICTION":
            d = elsewhere(n, d, key, num, agree, "paper" if STRICT_ELSEWHERE else rk.elsewhere)
        if d == "CONTRADICTION" and REQUIRE_LABELS:
            c0 = src[key][1]
            if not (c0.row_label or "").strip() and not any((h or "").strip() for h in (c0.col_header or [])):
                d = "UNLABELED_CELL"
        if TRACE is not None:
            TRACE.append({"page": st.page, "text": st.text, "value": st.text[s:e], "decision": d,
                          "cell": key and ctext[key], "cell_value": key and src[key][1].text,
                          "top": [(ctext[k][:80], src[k][1].text, round(v, 2)) for k, v in ranked[:3]]})
        skipped[f"ttg:{d.lower()}"] += 1
        if d in ("SUPPORTED", "CONTRADICTION", "REVIEW"):
            found.append((st, s, e, n, key, d, why))
    per_cell = Counter((f[0].block, f[4]) for f in found)
    for st, s, e, n, key, d, why in found:
        if d != "SUPPORTED" and per_cell[(st.block, key)] > 1:
            skipped["ttg:list_ambiguous"] += 1        # several values of one sentence on one cell: a list
            continue
        t, c = src[key]
        name = anchor._name_of(c.row_label or "")[0] or (c.row_label or "")
        header = next((h for h in reversed(c.col_header or []) if len(re.findall(r"[A-Za-z]", h)) >= 2),
                      c.col_header[-1] if c.col_header else "")
        cell = anchor._cell_claim(t, c, name, header)
        boxes = st.boxes(s, e)
        page, bbox = boxes[0] if boxes else (st.page, None)
        reason = (f"Mô hình xếp hạng ô (TTG) chọn {t.label}, hàng “{c.row_label}”, cột “{header}”"
                  + (f" / “{' / '.join(c.groups)}”" if c.groups else ""))
        if why:
            reason += f"; hai số {why}"
        if d == "REVIEW":
            reason += "; giá trị của câu có ở một bảng khác"
        texts.append({
            "record_kind": "text", "source": "ttg", "page": page, "bbox": bbox, "boxes": boxes,
            "value_text": st.text[s:e], "_num": n, "percent_context": False,
            "section_kind": st.section_kind, "section_title": st.section_title,
            "evidence": st.text.strip(), "evidence_span": [s, e], "block": st.block,
            "markers": {"bound": None, "aggregate": None}, "table_ref": t.table_id,
            "metric": dict(cell["metric"]), "model": dict(cell["model"], how="ttg"),
            "dataset": dict(cell["dataset"]) if cell["dataset"] else None, "dataset_multi": False,
            "split": None, "conf": 0.5, "role": "absolute_result", "conditions": [],
            "caveats": ["Ô bảng do mô hình xếp hạng TTG chọn từ ngữ cảnh câu"],
            "_pinned": cell, "_pinned_src": c, "_pin_reason": reason, "_force_b": True,
            "_verdict": "match" if d == "SUPPORTED" else "ttg",
        })
        cells.append(cell)
    return texts, cells, skipped


# Platform guards on top of the research decision (precision first; chosen on Test_Matcher v2, a dev benchmark):
STRICT_ELSEWHERE = True   # drop a flag whenever the sentence's value is printed in any cell ("paper" mode), not
                          # only in the same table: a value printed elsewhere is too weak for a report finding
REQUIRE_LABELS = True     # a flag needs a cell with a row label or a column header (unlabeled cells are guesses)
VALUE_FIRST = False       # value_first.py decision (research/latex_fusion phase 1); off until validated
USE_NUMFRAME = True       # with VALUE_FIRST: the NumFrame tagger (numframe.py) judges the fields, when installed
TRACE: list | None = None       # set to a list to record every decision
_RANKER: dict = {}


def default_dir() -> Path | None:
    d = os.environ.get("PAPERGUARD_TTG_DIR")
    if d:
        return Path(d)
    p = Path(__file__).resolve().parents[3] / "models" / "ttg_ranker"
    return p if (p / "ttg_config.json").exists() else None


def get_ranker() -> Ranker | None:
    """The TTG ranker when installed (env PAPERGUARD_TTG_DIR or backend/models/ttg_ranker), else None."""
    if "m" not in _RANKER:
        d = default_dir()
        try:
            _RANKER["m"] = Ranker(d) if d and (Path(d) / "config.json").exists() else None
        except Exception:                             # no torch / broken model: the rules still run
            _RANKER["m"] = None
    return _RANKER["m"]
