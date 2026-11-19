"""Cell facts: every numeric table cell as a self-describing record (row path, column path, model, variant, dataset,
metric, condition), and the field-wise gate a text-vs-table MISMATCH must pass before it is reported.

The gate (switch GATE): a sentence value may contradict a cell only when that cell is the ONE fact of its method
compatible with every field the sentence states:
  * `fact_conflict:<field>`  the sentence names another value of a field of this method's rows (another dataset /
                             condition / variant of the same method) and not this cell's value;
  * `fact_value_elsewhere`   an equally compatible cell of the same method holds the stated value;
  * `fact_not_unique`        several cells are equally compatible: which one is meant is not stated.
A match is never gated. Facts use only the table and its generic semantics (table_semantics), never test data."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

GATE = True

FIELDS = ("dataset", "condition", "variant", "metric")


@dataclass
class CellFact:
    cell_id: str                      # "<table_id>:r<row>c<col>"
    table_id: str
    table_label: str
    row: int
    col: int
    value_text: str
    row_path: list = field(default_factory=list)   # row-group labels, then the row label
    col_path: list = field(default_factory=list)   # column header path, top -> bottom
    model: str | None = None
    variant: str | None = None
    dataset: str | None = None
    metric: str | None = None
    condition: str | None = None
    row_role: str | None = None
    col_role: str | None = None
    tokens: dict = field(default_factory=dict, repr=False)   # field -> token set (not serialised)

    def ref(self) -> str:
        """"Table 1 · hàng R3 (DVBE [26]) · cột C4 (CUB › N) = 53.2"."""
        return (f"{self.table_label} · hàng R{self.row} ({' › '.join(self.row_path)[:70]}) · "
                f"cột C{self.col} ({' › '.join(self.col_path)[:60] or '—'}) = {self.value_text}")

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("tokens", None)
        d["ref"] = self.ref()
        return d


def _val(f):
    return str(f.value) if f is not None and f.known else None


def build_facts(tables, sem: dict) -> dict:
    """(table_id, row, col) -> CellFact for every numeric cell. `sem` is anchor.table_records()."""
    from .anchor import _tokens
    from .table_semantics import identity_tokens
    out = {}
    for t in tables:
        rec = sem.get(t.table_id)
        cols = {c.col: c for c in rec.columns} if rec else {}
        rows = {r.row: r for r in rec.rows} if rec else {}
        for c in t.cells:
            if c.value is None:
                continue
            ci, ri = cols.get(c.col), rows.get(c.row)
            base, desc = identity_tokens(ri)
            ds = _val(ci.dataset) if ci else None
            if ds is None and ri is not None:
                ds = _val(ri.evaluation_dataset)
            met = (_val(ci.metric) if ci else None) or (c.col_header[-1] if c.col_header else None)
            cond = _val(ri.condition) if ri else None
            var = _val(ri.model_variant) if ri else None
            f = CellFact(f"{t.table_id}:r{c.row}c{c.col}", t.table_id, t.label, c.row, c.col, c.text,
                         list(c.groups or []) + [c.row_label], list(c.col_header or []),
                         _val(ri.model) if ri else None, var, ds, met, cond,
                         ri.role if ri else None, ci.role if ci else None)
            f.tokens = {"base": base or "", "variant": desc,
                        # no semantic dataset: the group headers above the column / the row groups stand in for it
                        "dataset": _tokens(ds) if ds else _tokens(" ".join(list(c.col_header[:-1]) + list(c.groups or []))),
                        "condition": _tokens(cond) if cond else set(),
                        "metric": _tokens(met) if met else set()}
            out[(t.table_id, c.row, c.col)] = f
    return out


def _named(f: CellFact, fld: str, words: set) -> bool:
    tk = f.tokens.get(fld) or set()
    return bool(tk) and tk <= words


def _family(f: CellFact, facts: dict) -> list:
    """Cells of the same method in the same table (same base name; the same row when the method is unknown)."""
    b = f.tokens.get("base")
    return [g for g in facts.values() if g.table_id == f.table_id and
            ((b and g.tokens.get("base") == b) or (not b and g.row == f.row))]


def conflicts(f: CellFact, fam: list, words: set) -> list:
    """Fields where the sentence names a sibling's value and not this cell's."""
    out = []
    for fld in ("dataset", "condition", "variant"):
        mine = f.tokens.get(fld) or set()
        if mine and mine <= words:
            continue
        for g in fam:
            other = (g.tokens.get(fld) or set()) - mine
            if other and other <= words and not (mine and mine <= words):
                out.append(fld)
                break
    return out


def score(f: CellFact, words: set) -> int:
    return sum(_named(f, fld, words) for fld in FIELDS)


def gate(f: CellFact | None, facts: dict, words: set, n, agree, typo: bool = False) -> str | None:
    """Reason to drop a MISMATCH pinned to fact f, or None when f is the unique compatible fact. For a misprint
    (`typo`: the only cell that looks like a mistyping of the value) the typo relation is what makes the cell unique,
    so only the field conflicts are checked."""
    if not GATE or f is None:
        return None
    fam = _family(f, facts)
    bad = conflicts(f, fam, words)
    if bad:
        return "fact_conflict:" + bad[0]
    if typo:
        return None
    s = score(f, words)
    named = {fld for fld in FIELDS if _named(f, fld, words)}
    peers = [g for g in fam if g is not f and not conflicts(g, fam, words)
             and {fld for fld in FIELDS if _named(g, fld, words)} >= named and score(g, words) >= s]
    peers = [g for g in peers if _num(g) is not None and (_num(g).decimals > 0) == (n.decimals > 0)]
    if any(agree(n, _num(g)) for g in peers):
        return "fact_value_elsewhere"
    if peers:
        return "fact_not_unique"
    return None


_NUMS: dict = {}


def _num(g: CellFact):
    from .numbers import parse_number
    if g.cell_id not in _NUMS or _NUMS[g.cell_id][0] != g.value_text:
        _NUMS[g.cell_id] = (g.value_text, parse_number(g.value_text))
    return _NUMS[g.cell_id][1]


def sentence_words(text: str, abbr: dict | None = None) -> set:
    from .anchor import _expand, _tokens
    from .table_semantics import expand_conditions
    t = expand_conditions(text)
    return _tokens(_expand(t, abbr, long=False)) if abbr is not None else _tokens(t)


def explain(f: CellFact, words: set) -> str:
    """Which fields of the cell the sentence states: "dataset CUB ✓, metric N ✓, variant —"."""
    bits = []
    for fld, vi in (("dataset", "dataset"), ("metric", "metric"), ("condition", "điều kiện"), ("variant", "biến thể")):
        v = getattr(f, fld)
        if v:
            bits.append(f"{vi} {v} " + ("✓" if _named(f, fld, words) else "(câu không nêu)"))
    return ", ".join(bits)

