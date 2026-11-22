"""Value-first decision for the TTG stage (research/latex_fusion phase 1, no training).

The TTG ranker orders the cells by context only (the value is masked). The original decision looks for the value in
the top K cells. This one starts from the value:
  * cells that hold the sentence's value -> a match on the best of them by  sc + LAM * slot  when the cell is the
    only one, beats the others by GAP, or is in the TTG top K; a value with few digits (< SHORT) also needs a named
    field, since short values coincide often;
  * no cell holds the value -> a flag (tier B) on the best typo-compatible cell when it is in the TTG top max_rank
    (the original rule), or names THETA fields of the sentence, or is the only typo-compatible cell in the TTG top
    TYPO_UNIQUE_R and names at least UNIQ_SLOT field(s).
slot = fields of the cell the sentence or the previous one names (method, dataset, condition, variant, metric)
       + 0.5 if the sentence cites the cell's table - 1.5 if it names another dataset / condition of the same method.
A value said as a difference ("by 2.1", "a 3.4% gain") is compared only with signed cells (+2.1), and a speed-up
("4.5x") only with x cells.
Chosen on val (Claude-checked silver labels) and dev (distant labels): research/latex_fusion/README.md, phase 1.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

# typo_unique_r = 0: the "only typo cell in the top 20" flag added +0.7 pt of misprints caught on val at no extra false
# flag, but +2 pt at +3 false flags (9 -> 12) on dev: off, precision first.
PARAMS = {"lam": 0.5, "gap": 2.0, "short": 3, "theta": 2, "r_c": 10, "typo_unique_r": 0, "uniq_slot": 1}

GAIN_BEFORE = re.compile(r"(?:\bby|\bgains?(?: of)?|improvements?(?: of)?|increases?(?: of)?|boosts?(?: of)?|margin of|"
                         r"drops?(?: of)?|decreases?(?: of)?|reduces?(?: \w+)? by)\s*(?:about|around|up to|over|nearly|"
                         r"approximately|~)?\s*$", re.I)
GAIN_AFTER = re.compile(r"^\s*%?\s*(?:\(?\s*(?:absolute|relative)|improvements?|gains?|increases?|higher|better|lower|"
                        r"boosts?|drops?|points?|pp\b|p\.p\.)", re.I)
SIGNED = re.compile(r"^\s*[(\[]?\s*[+\-−↑↓]")
TABLE_REF = re.compile(r"(?:Table|Tab\.)\s*(\d+)")


def is_gain(text: str, s: int, e: int) -> bool:
    """The sentence value is a difference ("improves by 2.1", "a 3.4% gain"), not a score."""
    return bool(GAIN_BEFORE.search(text[max(0, s - 30):s]) or GAIN_AFTER.match(text[e:e + 25])
                or (s > 0 and text[s - 1] == "+"))


def _times(n) -> bool:
    u = (n.unit or "").lower()
    return "x" in u or "×" in u


class Cells:
    """The paper's numeric cells with what the slot score needs."""

    def __init__(self, keys: list, facts: dict, src: dict):
        from .anchor import _tokens
        self.keys = keys
        self.facts = facts
        self.src = src
        self.base_tok = {k: _tokens(facts[k].tokens.get("base") or "") for k in keys}
        self.fam = defaultdict(list)
        for k in keys:
            self.fam[self._fam(k)].append(k)
        self.signed = {k: bool(SIGNED.match(src[k][1].text)) for k in keys}
        self.labeled = {k: bool((src[k][1].row_label or "").strip()) or
                        any((h or "").strip() for h in (src[k][1].col_header or [])) for k in keys}
        self.tnum = {k: (re.search(r"(\d+)", src[k][0].label or "") or [None, None])[1] for k in keys}
        self._strings = None

    def _cell_strings(self):
        """Per cell and field, the names a NumFrame span may match: (squashed, tokens) pairs (numframe.same)."""
        if self._strings is not None:
            return self._strings
        from . import numframe as NF
        from .anchor import _name_of
        from .vocab import OURS_LABEL_RE

        def prep(xs):
            out = []
            for x in xs:
                x = NF.clean(x or "")
                if len(NF.squash(x)) >= 2:
                    out.append((NF.squash(x), NF.toks(x)))
            return out
        st = {}
        for k in self.keys:
            f, c = self.facts[k], self.src[k][1]
            hdr = [h for h in (c.col_header or []) if h and h.strip()]
            st[k] = {"MODEL": prep([f.model, _name_of(NF.clean(c.row_label or ""))[0]]),
                     "DATASET": prep([f.dataset] + hdr[:-1] + list(c.groups or [])),
                     "METRIC": prep([f.metric] + hdr[-1:]),
                     "COND": prep([f.condition, f.variant] + hdr[:-1]),
                     "ours": bool(OURS_LABEL_RE.search(c.row_label or "")) or
                     any(OURS_LABEL_RE.search(g or "") for g in (c.groups or []))}
        self._strings = st
        return st

    def _fam(self, k):
        return k[0], self.facts[k].tokens.get("base") or f"row{k[1]}"

    def slots(self, words: set, text: str, prev: str, frame: dict | None = None) -> tuple[list, list]:
        """Fields of each cell the number's context names. With a NumFrame `frame` ({type: [span]}), a field the tagger
        found a span for is judged by that span (named, or a conflict when the span names another row / column /
        sibling of the cell); the other fields by the words of the sentence and the previous one."""
        tl = set(TABLE_REF.findall(text + " " + (prev or "")))
        frame = {t: v for t, v in (frame or {}).items() if v}
        fm = self._frame_match(frame) if frame else None
        slot, nslot = [], []
        for i, k in enumerate(self.keys):
            tk = self.facts[k].tokens
            bow = {"MODEL": bool(self.base_tok[k]) and self.base_tok[k] <= words}
            for fld, typ in (("dataset", "DATASET"), ("condition", "COND"), ("variant", "COND"), ("metric", "METRIC")):
                t = tk.get(fld) or set()
                bow[typ] = bow.get(typ, False) or (bool(t) and t <= words)
            named, conflict = 0, 0
            for typ in ("MODEL", "DATASET", "METRIC", "COND"):
                if fm is not None and typ in frame:        # the tagger adds evidence; it never removes the words'
                    hit, other = fm[typ][i]
                    named += int(hit or bow[typ])
                    conflict |= int(other and not hit and not bow[typ])
                else:
                    named += int(bow[typ])
            if fm is None or not ({"DATASET", "COND"} & set(frame)):
                for fld in ("dataset", "condition"):
                    mine = tk.get(fld) or set()
                    if mine and mine <= words:
                        continue
                    if any(g != k and (other := (self.facts[g].tokens.get(fld) or set()) - mine) and other <= words
                           for g in self.fam[self._fam(k)]):
                        conflict = 1
                        break
            nslot.append(named)
            slot.append(named + 0.5 * (self.tnum[k] is not None and self.tnum[k] in tl) - 1.5 * conflict)
        return slot, nslot

    def _frame_match(self, frame: dict) -> dict:
        """{type: [(span names this cell, span names a rival cell: another row (MODEL) or column (METRIC) of the
        table, another cell of the same method (DATASET, COND))]} per cell."""
        from . import numframe as NF
        st = self._cell_strings()
        sp = {t: [(NF.squash(x), NF.toks(x), NF.is_ours_phrase(x)) for x in v] for t, v in frame.items()}

        def hit_one(span, cand):
            a, ta = span[0], span[1]
            for b, tb in cand:
                if a == b or (min(len(a), len(b)) >= 4 and (a in b or b in a)) or                         (ta and tb and len(ta & tb) / len(ta | tb) >= 0.6):
                    return True
            return False
        hits = {t: [any((typ_s[2] and t == "MODEL" and st[k]["ours"]) or hit_one(typ_s, st[k][t]) for typ_s in sp[t])
                    for k in self.keys] for t in sp}
        out = {}
        for t in sp:
            h = hits[t]
            if t in ("MODEL", "METRIC"):
                axis = 1 if t == "MODEL" else 2                     # rival = another row / column of the table
                lines = defaultdict(set)
                for i, k in enumerate(self.keys):
                    if h[i]:
                        lines[k[0]].add(k[axis])
                out[t] = [(h[i], bool(lines[k[0]] - {k[axis]})) for i, k in enumerate(self.keys)]
            else:                                                   # rival = another cell of the same method
                fam = Counter(self._fam(k) for i, k in enumerate(self.keys) if h[i])
                out[t] = [(h[i], fam[self._fam(k)] - int(h[i]) > 0) for i, k in enumerate(self.keys)]
        return out

    def masks(self, n, gain: bool, agree) -> tuple[list, list]:
        from . import ttg_linker as TL
        from .numbers import typo_reason
        ag, ty = [], []
        for k in self.keys:
            c = self.src[k][1].value
            ok = gain == self.signed[k]
            ag.append(ok and agree(n, c))
            ty.append(ok and _times(n) == _times(c) and TL.compatible(n, c) and bool(typo_reason(n, c, *TL.factor(n, c))))
        return ag, ty


def decide(n, sc: list, rank: list, slot: list, nslot: list, ag: list, ty: list, labeled: list, k: int,
           max_rank: int, max_margin: float, prm: dict = PARAMS) -> tuple[str | None, int | None]:
    """-> ("SUPPORTED" | "CONTRADICTION" | None, index of the cell)."""
    tot = [a + prm["lam"] * b for a, b in zip(sc, slot)]
    idx = [i for i, x in enumerate(ag) if x]
    if idx:
        best = max(idx, key=lambda i: tot[i])
        others = [tot[i] for i in idx if i != best]
        short = len(re.sub(r"\D", "", n.text.split("±")[0])) < prm["short"]
        if short and slot[best] < 1:
            return None, None
        if len(idx) == 1 or (others and tot[best] - max(others) >= prm["gap"]) or rank[best] < k:
            return "SUPPORTED", best
        return None, None
    idx = [i for i, x in enumerate(ty) if x]
    if not idx:
        return None, None
    best = max(idx, key=lambda i: tot[i])
    top = max(sc)
    base_ok = rank[best] < max_rank and top - sc[best] <= max_margin
    slot_ok = nslot[best] >= prm["theta"] and slot[best] > 0 and rank[best] < prm["r_c"] and \
        not any(nslot[i] >= nslot[best] for i in idx if i != best)
    uniq = [i for i in idx if rank[i] < prm["typo_unique_r"]]
    uniq_ok = len(uniq) == 1 and uniq[0] == best and slot[best] >= prm["uniq_slot"]
    if (base_ok or slot_ok or uniq_ok) and labeled[best]:
        return "CONTRADICTION", best
    return None, None
