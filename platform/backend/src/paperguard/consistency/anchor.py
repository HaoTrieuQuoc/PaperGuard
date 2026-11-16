"""Table-anchored claims: start from the paper's own tables, then look for sentences that report a cell.

The rule extractor (extract.py) starts from sentences and needs a dictionary to recognise the metric, the model
and the dataset of a number. Papers name their metrics and methods in many ways ("magnitude importance",
"scaled CD", "R@100"), so most claims never reach the comparison. Here the vocabulary comes from the paper:

* every table row gives a method name (its row label, without the parenthesised condition),
* every column gives its own context words (header lines and group label, e.g. dataset),
* a sentence that names a row is read number by number: the number is compared with the row's cells whose
  column words also appear in the sentence.

A number equal to such a cell is "supported". When exactly one cell fits the sentence and the number differs,
the pair is a candidate contradiction; when several cells fit equally, nothing is claimed (only the best-scoring
cell is kept, at review level). No dictionary, no learned model.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from . import vocab as V
from .numbers import Number, find_numbers, is_year, near_miss

STOP = {
    "the", "of", "and", "on", "in", "for", "with", "to", "a", "an", "by", "at", "is", "are", "as", "or", "vs",
    "our", "ours", "method", "methods", "model", "models", "result", "results", "score", "scores", "value", "values",
    "table", "test", "mean", "avg", "average", "all", "total", "best", "performance", "metric", "metrics", "set",
    "data", "dataset", "datasets", "task", "tasks", "setting", "baseline", "proposed", "approach", "we", "it",
}
GENERIC_NAMES = {"ours", "our", "baseline", "proposed", "average", "mean", "total", "all", "overall", "full",
                 "default", "none", "random", "oracle", "upper bound", "lower bound", "gain", "improvement"}
TOKEN_RE = re.compile(r"[a-z0-9@]+(?:[-+.'][a-z0-9@]+)*")
REF_BEFORE = re.compile(r"(?:Table|Tab\.|Fig\.|Figure|Eq\.|Section|Sec\.|§|Theorem|Lemma|\[)\s*$", re.I)
RELATIVE = re.compile(r"\b(?:by|gain(?:s|ed)?\s+of|improv\w*|increase\w*|decrease\w*|reduc\w*|drop\w*|"
                      r"outperform\w*|surpass\w*|higher|lower|more|less|within)\b(?:[^.]|\.\d){0,30}$", re.I)
PAREN_COND = re.compile(r"\s*[\(\[][^)\]]*[\)\]]\s*")
# a method/system name, not an ordinary word: an inner capital (ResNet, HeadGaS), an acronym (MFDG), a digit or a
# symbol (U-Net+DTB, R@50). Row labels such as "Model", "Sparse", "Negation" or "Snacks" are categories, not methods.
NAME_SHAPE = re.compile(r"[a-z][A-Z]|[A-Z]{2,}|\d|[+@_]|^[a-z]{2,}-[a-z]{2,}$")
# "a 5.9% and 5.8% increase": the word after the last value of a list applies to every value
LIST_TAIL = re.compile(r"^(?:\s*(?:,|and|or)\s*[-+]?\d+(?:\.\d+)?\s*%?)+")
RELATIVE_AFTER = re.compile(r"^\s*%?\s*(?:\w+\s+){0,2}?(?:reduction|improvement|gain|increase|decrease|drop|boost|"
                            r"better|worse|higher|lower|faster|slower|fewer|more|less|times|fold)\b|^\s*[×x]\b|^\s*%?\s*[↑↓]", re.I)
# words that may follow a reported value without making it a count ("36.66 dB", "5.43 points")
UNIT_WORDS = {"db", "points", "point", "pts", "percent", "percentage", "absolute", "relative", "top-1", "top-5",
              "and", "or", "on", "in", "for", "with", "at", "when", "while", "which", "than", "compared", "versus",
              "respectively", "accuracy", "acc", "error", "lower", "higher", "better", "worse"}
# "our model", "our deblurring method", "the proposed framework", "we obtain": the row labelled Ours / Proposed
_HEAD = (r"method|model|approach|framework|network|net|system|algorithm|technique|pipeline|architecture|"
         r"classifier|detector|estimator|regressor|policy|agent|strategy|variant|solution|scheme|baseline")
OURS_SENT = re.compile(r"\b(?:our(?:s\b|\s+(?:[\w-]+\s+){0,2}?(?:" + _HEAD + r")s?\b)|the\s+proposed\s+(?:[\w-]+\s+){0,1}?"
                       r"(?:" + _HEAD + r")s?\b|we\s+(?:achieve|obtain|attain|reach|get)s?\b)", re.I)
# the paper's own method, named where it is introduced: "we propose SGPD, ...", "we present LetsMap", "a framework
# called DiffusAL", "Diffusion-based Active Learning (DiffusAL)". Rows of that name are what "our method" refers to.
PROPOSE_RE = re.compile(r"\bwe\s+(?:here\s+|also\s+|further\s+)?(?:propose|present|introduce|develop|devise|design|"
                        r"call|name|term|dub)(?:s|d)?\b(?P<rest>[^.;]{0,160})", re.I)
CALLED_RE = re.compile(r"\b(?:called|named|dubbed|termed|coined|denoted(?:\s+as)?|referred\s+to\s+as)\s+[\"“]?"
                       r"(?P<name>[A-Za-z][\w+@.-]*[\w+@])")
ACRO_RE = re.compile(r"\((?P<name>[A-Za-z][\w+@.-]*[\w+@])\)")
LEAD_RE = re.compile(r"^\s*(?:(?:a|an|the)\s+)?(?:(?:new|novel|simple|general|unified)\s+)?"
                     r"(?P<name>[A-Za-z][\w+@.-]*[\w+@])\s*(?:[,:(—–]|which\b|that\b|to\b|for\b|as\b)")


def own_method_names(sents) -> set[str]:
    """Names the paper gives its own method (normalised), from the sentences that introduce it."""
    out = set()
    for sent in sents:
        if sent.section_kind in ("related_work", "references", "back"):
            continue
        for m in PROPOSE_RE.finditer(sent.text):
            rest = m.group("rest")
            cands = [x.group("name") for x in CALLED_RE.finditer(rest)] + [x.group("name") for x in ACRO_RE.finditer(rest)]
            lead = LEAD_RE.match(rest)
            if lead:
                cands.append(lead.group("name"))
            for n in cands:
                n = n.rstrip(".-")
                if re.search(NAME_SHAPE, n) and n.lower() not in GENERIC_NAMES and not n.isdigit():
                    out.add(n)
    # the paper's own method is named again and again; a name used once or twice is a tool or a baseline
    body = " ".join(s.text for s in sents)
    return {V.norm(n) for n in out if len(re.findall(r"(?<![\w-])" + re.escape(n) + r"(?![\w])", body)) >= 4}


def proper_names(sents) -> set[str]:
    """Capitalised one-word names used mid-sentence at least twice (Videoshop, Generalize): names of this paper."""
    cnt = Counter()
    for s in sents:
        for m in re.finditer(r"(?<=[a-z,;:)] )([A-Z][a-z]{3,}[a-z0-9]*)(?![\w-])", s.text):
            cnt[m.group(1)] += 1
    return {w for w, n in cnt.items() if n >= 2}


TIME_WORDS = {"time", "times", "runtime", "latency", "overhead", "s", "sec", "second", "ms", "min", "minute", "hour",
              "hrs", "h", "speed", "duration", "training", "inference", "cpu", "wall-clock", "wallclock"}

SPLIT_AFTER = re.compile(r"(?:for|in|of)\s+(?:the\s+)?(?:training|validation|testing|test|train|val|dev)\b|"
                         r"\b(?:training|validation|test)\s+(?:set|split|samples?|images?)\b", re.I)
CITE_BRACKETS = re.compile(r"\[[\d,\s–-]+\]")


ABBR = [(re.compile(r"\brecall@"), "r@"), (re.compile(r"\bprecision@"), "p@"), (re.compile(r"\bndcg@"), "n@"),
        (re.compile(r"\bhit(?:\s*rate)?@"), "hr@"), (re.compile(r"\baccuracy\b"), "acc"), (re.compile(r"\bf1[- ]score\b"), "f1")]


WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
NUM_WORDS = re.compile(r"\b(?:" + "|".join(WORD_NUM) + r")\b")


def _tokens(text: str) -> set[str]:
    t = text.lower().replace("‐", "-").replace("–", "-")
    t = re.sub(r"\s*@\s*", "@", t)                      # "R @50" -> "r@50"
    t = re.sub(r"\b([a-z]) (\d)\b", lambda m: m.group(1) + m.group(2), t)   # "F 1" -> "f1"
    for rx, rep in ABBR:
        t = rx.sub(rep, t)
    t = NUM_WORDS.sub(lambda m: str(WORD_NUM[m.group(0)]), t)            # "one-step" -> "1-step"
    t = re.sub(r"(?<=\d)-(?=[a-z])", " ", t)                               # "1-step" -> "1 step"
    out = set()
    words = TOKEN_RE.findall(t)
    words += [p for w in words if "-" in w for p in w.split("-")]       # "tarn-to-brittany" also names "tarn"
    for w in words:
        if (len(w) >= 2 or any(ch.isdigit() for ch in w)) and w not in STOP:
            out.add(w[:-1] if len(w) > 3 and w.endswith("s") and w[-2] not in "su" else w)   # steps -> step
    return out


_METRIC_ANY = re.compile(r"(?<![a-z0-9])(?:" + "|".join(V.METRICS.values()) + r")(?![a-z0-9])", re.I)
METHOD_HDR_RE = re.compile(r"^(?:methods?|models?|approach(?:es)?|algorithms?|systems?|baselines?|networks?|tools?|solvers?)$", re.I)


def _method_like_header(h: str) -> bool:
    """A column header that names a method (SGPD, ZIP-dLBM, MAD) rather than a metric (F1, R@50, mIoU, Time)."""
    h = (h or "").strip()
    if not h or _METRIC_ANY.search(h) or re.search(r"[↑↓%#]|\btime\b|\bmemory\b|\bsize\b|\bparams?\b", h, re.I):
        return False
    return _name_regex(_name_of(h)[0]) is not None


def _name_of(row_label: str) -> tuple[str, list[str]]:
    """'OBD(adversarial label)' -> ('OBD', ['adversarial label']); 'CutOut [12]' -> ('CutOut', [])."""
    conds = [c.strip(" ()[]") for c in re.findall(r"[\(\[][^)\]]*[\)\]]", row_label)]
    conds = [c for c in conds if c and not re.fullmatch(r"[\d,\s–-]+|ours|our", c, re.I)]
    name = PAREN_COND.sub(" ", row_label)
    name = re.sub(r"[†‡*§¶]+", " ", name)
    name = re.sub(r"\s+", " ", name).strip(" :-")
    return name, conds


def _name_regex(name: str, proper: set | frozenset = frozenset()) -> re.Pattern | None:
    if len(name) < 3 or name.lower() in GENERIC_NAMES or not re.search(r"[A-Za-z]", name):
        return None
    if not NAME_SHAPE.search(name) and name not in proper:
        return None                                    # "Videoshop" passes only as a proper noun of this paper
    if re.fullmatch(r"[\d.,%\s]+", name):
        return None
    if re.search(r"[A-Z]\s+[A-Z]|\s-|-\s", name):        # "ZI P -dLBM": letters the PDF split apart
        chars = [re.escape(ch) for ch in re.sub(r"[\s\-‐–]+", "", name)]
        return re.compile(r"(?<![\w-])" + r"[\s\-‐–]?".join(chars) + r"(?![\w])", re.I)
    parts = [re.escape(p) for p in re.split(r"[\s\-‐–]+", name) if p]
    if not parts:
        return None
    body = r"[\s\-‐–]?".join(parts)
    return re.compile(r"(?<![\w-])" + body + r"(?![\w])", re.I)


def _row_labels(t) -> dict[int, str]:
    """Row labels with vertically merged cells filled in. A multirow label ("Split CIFAR10" printed once, in the
    middle of its five rows) covers the empty rows up to half-way to the next printed label."""
    printed = {}
    for c in t.cells:
        if (c.row_label or "").strip():
            printed.setdefault(c.row, c.row_label)
    rows = sorted({c.row for c in t.cells})
    if not printed or len(printed) == len(rows):
        return printed
    keys = sorted(printed)
    out = {}
    for r in rows:
        if r in printed:
            out[r] = printed[r]
            continue
        k = min(keys, key=lambda k: (abs(k - r), k < r))      # nearest printed label; ties go to the one above
        out[r] = printed[k]
    return out


def _transposed(t) -> bool:
    """Methods in columns: the label column is headed Dataset / Benchmark / Task (e.g. "Datasets | Steps | LSTM | VNN")."""
    heads = {h for c in t.cells for h, _ in (c.label_parts or [])} | {c.label_header for c in t.cells if c.label_header}
    if not any(V.DATASET_HEADER_RE.match((h or "").strip()) for h in heads):
        return False
    lead = _lead_cells(t)
    cols = {c.col_header[-1] for c in t.cells if c.col_header and c not in lead.values()}
    named = [h for h in cols if _name_regex(_name_of(h)[0]) is not None]
    return len(cols) >= 2 and len(named) * 2 > len(cols)     # "LSTM | VNN | STVNN", not "#Nodes | #Edges"


def _lead_cells(t) -> dict[int, object]:
    """row -> its first numeric cell when that column holds a setting (integers, the same values repeating per
    block: "Memory budget 100/200/500", "Steps 1/3/5") rather than results."""
    first = defaultdict(list)
    for c in t.cells:
        if c.col == min(x.col for x in t.cells if x.row == c.row):
            first[c.col].append(c)
    out = {}
    for col, cs in first.items():
        vals = [x.value for x in cs]
        if len(cs) >= 3 and all(v.decimals == 0 and not v.std for v in vals) and len({v.value for v in vals}) < len(vals):
            out.update({x.row: x for x in cs})
    return out


def _direction_ok(label: str, sentence: str) -> bool:
    """A transfer label "A → B" / "A-to-B" matches a sentence only if A comes before B in it (when both appear)."""
    m = re.match(r"^\s*(.+?)\s*(?:→|->|⇒|\bto\b)\s*(.+?)\s*$", label or "")
    if not m:
        return True
    a, b = (re.escape(x.strip().split()[0].lower()) for x in m.groups())
    s = sentence.lower()
    ia, ib = re.search(r"(?<![a-z])" + a, s), re.search(r"(?<![a-z])" + b, s)
    return not (ia and ib) or ia.start() < ib.start()


def build_rows(tables, own: set | frozenset = frozenset(), proper: set | frozenset = frozenset()) -> list[dict]:
    """Entities with their numeric cells. An entity is a method named by a row label, or, in a transposed table, by
    a column header. For each cell: `metric` = the words of the column line closest to the cell (or the row label
    when the entity is a column), `group` = the upper header lines and group labels (dataset / setting)."""
    rows: dict[tuple, dict] = {}
    cur_proper = [frozenset()]

    def add(t, key, label, c, metric_text, group_text, row_label=None):
        name, conds = _name_of(label or "")
        rx = _name_regex(name, cur_proper[0])
        if rx is None:
            return
        r = rows.setdefault(key, {"table": t, "name": name, "conds": conds, "rx": rx, "cells": [], "axis": key[1]})
        r["cells"].append({"cell": c, "col": _tokens(metric_text), "group": _tokens(group_text),
                           "caption": _tokens(t.caption), "label": row_label or label})

    for t in tables:
        labels = _row_labels(t)
        transposed = _transposed(t)
        lead = _lead_cells(t)
        heads = {h for c in t.cells for h, _ in (c.label_parts or [])} | {c.label_header for c in t.cells if c.label_header}
        method_table = any(re.search(r"\b(?:methods?|models?|approach(?:es)?|algorithms?|systems?|networks?)\b", h or "", re.I)
                           for h in heads)
        # "Model Dataset" merged into one label header: the first word of a merged label is the method only when the
        # first header word is Model/Method ("Dataset Method" -> "CIFAR-10 FedFa" starts with the dataset)
        method_first = any(re.match(r"\s*(?:methods?|models?|approach(?:es)?|algorithms?|systems?|networks?)\b", h or "", re.I)
                           for h in heads)
        cur_proper[0] = proper if method_table else frozenset()   # "Videoshop" in a Method column; "Gradable" is a category
        for c in t.cells:
            hdr = [h for h in (c.col_header or []) if len(re.findall(r"[A-Za-z]", h)) >= 2] or list(c.col_header or [])
            label = labels.get(c.row, c.row_label)
            if c in lead.values():
                continue                                       # "Memory budget 100", "Steps 3": a setting, not a result
            if not transposed:                               # in a transposed table the row label is a dataset
                name_part, extra = label, []
                parts = [(h or "", txt) for h, txt in (c.label_parts or []) if txt]
                if len(parts) >= 2:                          # "Model | Dataset" label columns: the method is one part
                    mi = next((k for k, (h, _) in enumerate(parts) if METHOD_HDR_RE.match(h.strip())), 0)
                    name_part = parts[mi][1]
                    extra = [txt for k, (_, txt) in enumerate(parts) if k != mi]
                add(t, (t.table_id, "row", name_part), name_part, c, hdr[-1] if hdr else "",
                    " ".join(hdr[:-1] + list(c.groups) + extra), row_label=label)
                # two label columns printed as one cell ("ResNet18-SPD Tiny ImageNet"): a distinctive first word
                # (digit or inner hyphen) is the method, the rest is context
                first, _, rest = (name_part or "").partition(" ")
                if rest and not extra and method_first and re.search(r"\d|[a-z]-[A-Z]|[A-Z]-", first) and len(first) >= 4                         and not re.match(r"\d", rest):
                    add(t, (t.table_id, "row", first), first, c, hdr[-1] if hdr else "",
                        " ".join(hdr[:-1] + list(c.groups) + [rest]), row_label=label)
                # a method may also head a column ("task | SGPD | Euler | HNN" not detected as transposed):
                # usable only when no row of this table is named and the sentence names the row (scored as context)
                if hdr and _method_like_header(hdr[-1]):
                    add(t, (t.table_id, "col", hdr[-1]), hdr[-1], c, " ".join([label] + list(c.groups)),
                        " ".join(hdr[:-1]), row_label=label)
            if transposed and hdr:
                # methods are columns, datasets are rows: the row (dataset + leading settings) is the cell's context
                setting = lead.get(c.row)
                ctx = " ".join([label] + list(c.groups) + ([" ".join(setting.col_header) + " " + setting.text] if setting else []))
                add(t, (t.table_id, "col", hdr[-1]), hdr[-1], c, ctx, " ".join(hdr[:-1]), row_label=label)
            named_own = bool(own) and not transposed and V.norm(_name_of(label or "")[0]) in own
            if V.OURS_LABEL_RE.search(label or "") or named_own:   # also reachable as "our method", "the proposed ..."
                key = (t.table_id, "ours", label)
                _, conds = _name_of(label)
                r = rows.setdefault(key, {"table": t, "name": "Ours", "conds": conds, "rx": OURS_SENT, "cells": [],
                                          "axis": "ours", "label": label})
                r["cells"].append({"cell": c, "col": _tokens(hdr[-1] if hdr else ""),
                                   "group": _tokens(" ".join(hdr[:-1] + list(c.groups))), "caption": _tokens(t.caption)})
    return [r for r in rows.values() if len(r["cells"]) >= 1]


def num_agree(a: Number, b: Number) -> bool:
    """Same value within the rounding of the printed digits; x100 only between a fraction and a percentage."""
    pa, pb = "%" in (a.unit or ""), "%" in (b.unit or "")
    pairs = [(1, 1)]
    def frac(x):
        return not x.unit and abs(x.value) <= 1 and x.decimals >= 2

    def pct(x, marked):
        return marked or (not x.unit and 1 < abs(x.value) <= 100)
    if frac(b) and pct(a, pa):                       # 0.923 vs 92.3 / 92.3%: a fraction and a percentage
        pairs.append((1, 100))
    if frac(a) and pct(b, pb):
        pairs.append((100, 1))
    for fa, fb in pairs:
        (a0, a1), (b0, b1) = a.interval(fa), b.interval(fb)
        if min(a1, b1) - max(a0, b0) > 1e-9:          # a real overlap, not two intervals touching
            return True
    return False


def _cell_claim(t, c, name: str, header: str) -> dict:
    """A table claim in the same shape as extract.table_claims, with the column header as metric."""
    group = " / ".join(c.groups)
    return {
        "record_kind": "table", "source": "anchor", "page": t.page, "bbox": c.bbox, "value_text": c.text,
        "_num": c.value, "percent_context": "%" in c.value.unit or "%" in t.caption,
        "metric": {"key": "col:" + V.norm(header or "value"), "text": header or "value", "how": "header"},
        "model": {"key": V.norm(name), "text": name, "ours": bool(V.OURS_LABEL_RE.search(c.row_label)), "how": "row"},
        "dataset": {"key": V.norm(group), "text": group, "how": "group"} if group else None,
        "split": None, "conditions": [], "section_kind": "table", "section_title": "",
        "table": {"table_id": t.table_id, "table_label": t.label, "caption": t.caption[:200], "row_label": c.row_label,
                  "col_header": " / ".join(c.col_header), "group": group, "row": c.row, "col": c.col, "page": t.page,
                  "caption_bbox": t.caption_bbox},
        "evidence": f"{t.label}: {c.row_text}", "markers": {"bound": None, "aggregate": None},
        "conf": 0.85, "caveats": [], "role": "absolute_result", "_anchor_only": True,
    }


def _one_digit_off(a: Number, b: Number) -> bool:
    """Same length and decimals, exactly one digit different (92.31 / 92.81): the other common typo."""
    da, db = re.sub(r"\D", "", a.text), re.sub(r"\D", "", b.text)
    diff = [i for i, (x, y) in enumerate(zip(da, db)) if x != y]
    return a.decimals == b.decimals and len(da) == len(db) >= 3 and len(diff) == 1 and diff[0] > 0   # not the leading digit


def _metric_keys(text: str) -> set[str]:
    return {k for k, rx in V.METRICS.items() if re.search(r"(?<![a-z0-9])(?:" + rx + r")(?![a-z0-9])", text, re.I)}


def _typo_rescue(n: Number, pool, agree, text: str = "", s: int = 0, e: int = 0, prev_end: int | None = None):
    """When the named row has no cell equal to the value, but exactly one cell that looks like it mistyped
    (swapped digits, one digit off), that cell is the one the sentence reports. Decimal values with >= 3 digits,
    written right after the row name ("LoA-Trans-B achieves a score of 90.06"), not inside a list of values, and
    not under a metric the sentence names that is not the cell's metric."""
    if n.decimals == 0 or len(re.sub(r"\D", "", n.text).strip("0")) < 3:     # "52.0" carries two digits
        return None
    if text:
        if prev_end is None or s - prev_end > 80:
            return None                               # "Our model achieved 42.8 AP ... outperforming CoDet"
        used = set()
        for _, _, m in find_numbers(CITE_BRACKETS.sub(" ", text[prev_end:s])):
            same_row = [x for _, x in pool if agree(m, x["cell"].value)]
            if not same_row:
                return None                           # a value between the name and this one belongs to something else
            used |= {id(x["cell"]) for x in same_row} # "53.2 for box AP and 46.9 ...": earlier values of this row
        pool = [(r, x) for r, x in pool if id(x["cell"]) not in used]   # "(74.5%), TF-TAS+KD (74.7%)": 74.5 is taken
        if re.match(r"\s*%?\s*(?:,|and\b|/)\s*[-+]?\(?\d", text[e:e + 14]) or re.search(r"\d\s*%?\s*,\s*(?:and\s+)?$", text[:s][-10:]):
            return None                               # "from 22.71, 14.08, and 13.4": one value per listed method
        said = _metric_keys(text[max(0, s - 60):e + 30])
    if text and said:
        pool = [(r, x) for r, x in pool
                if not (_metric_keys(" ".join(x["cell"].col_header or [])) and
                        not (_metric_keys(" ".join(x["cell"].col_header or [])) & said))]   # "45.6 AP" vs "MOTA"
    if any(agree(n, x["cell"].value) for _, x in pool):
        return None                                   # the value is in the row: not a typo of another cell
    hits = {}
    for r, x in pool:
        v = x["cell"].value
        if (near_miss(n, v, 1, 1) or "").startswith("đảo") or _one_digit_off(n, v):   # swapped / one digit off
            hits.setdefault(id(x["cell"]), (r, x))
    return next(iter(hits.values())) if len(hits) == 1 else None


TRACE: list | None = None      # set to a list to record why each sentence value was skipped (debug / benchmarks)


def _trace(text, value, why):
    if TRACE is not None:
        TRACE.append((text, value, why))


def anchor_claims(tables, sents, agree) -> tuple[list[dict], list[dict], Counter]:
    """(text claims pinned to a cell, the cells they are pinned to, skipped counts)."""
    from .checker import _FROM_TO, _VARIANT

    rows = build_rows(tables, own_method_names(sents), proper_names(sents))
    skipped = Counter()
    texts, cells = [], []
    if not rows:
        return texts, cells, skipped
    for sent in sents:
        if sent.section_kind in ("related_work", "references", "back"):
            continue
        text = sent.text
        hits = []
        for r in rows:
            for m in r["rx"].finditer(text):
                hits.append((m.start(), m.end(), r))
        if not hits:
            continue
        # "DivideMix with our estimator": a named method plus "our ..." is the row "DivideMix-Ours" / "DivideMix + Ours"
        named = [h for h in hits if h[2]["axis"] == "row"]
        combo = [(s0, e0, r) for s0, e0, r0 in named for _, _, r in hits if r["axis"] == "ours"
                 and r["table"] is r0["table"] and V.norm(r0["name"]) in V.norm(r.get("label") or "")
                 and V.norm(r0["name"]) != V.norm(r.get("label") or "")]
        if combo and any(h[2]["axis"] == "ours" for h in hits):
            hits = combo
        # a column header is used as the method only for transposed tables: when the sentence names no row of
        # that table (otherwise "R@50" or "BALD" columns would be taken for methods)
        row_tables = {h[2]["table"].table_id for h in hits if h[2]["axis"] == "row"}
        hits = [h for h in hits if h[2]["axis"] == "row" or h[2]["table"].table_id not in row_tables]
        if any(h[2]["axis"] != "ours" for h in hits):       # a named method beats "our method"
            hits = [h for h in hits if h[2]["axis"] != "ours"]
        if not hits:
            continue
        # prefer the longest names ("Min-PRv1(score)" over "Min-PRv1"), and rows whose condition the sentence states
        longest = max(e - s for s, e, _ in hits)
        hits = [h for h in hits if h[1] - h[0] >= min(longest, 3)]
        sent_words = _tokens(text)
        named_tables = {m.group(1) for m in re.finditer(r"\b(?:Table|Tab\.)\s*(\d+[a-z]?)", text)}
        sent_claims = []
        n_decimal_values = sum(1 for _, _, v in find_numbers(text) if v.decimals > 0)
        name_spans = [(s, e) for s, e, _ in hits] + [m.span() for m in CITE_BRACKETS.finditer(text)]
        for s, e, n in find_numbers(text):
            if any(a <= s < b for a, b in name_spans) or (s > 0 and (text[s - 1].isalpha() or text[s - 1] in "-_")):
                _trace(text, text[s:e], "inside_name")
                continue                                     # digits inside a name: ResNet-50, R@100
            if is_year(n) or REF_BEFORE.search(text[max(0, s - 12):s]) or re.search(r"[A-Za-z]-\s*$", text[max(0, s - 4):s]):
                _trace(text, text[s:e], "year_or_ref")
                continue                                     # "KITTI- 360": part of a name broken at a line end
            if n.decimals == 0 and not n.unit and n.value < 10:
                _trace(text, text[s:e], "small_int")
                continue
            before = text[max(0, s - 60):s]
            if _FROM_TO.search(before):
                skipped["anchor:from_to"] += 1
                _trace(text, text[s:e], "from_to")
                continue
            prev_hit = [h for h in hits if h[1] <= s]
            variant = bool(prev_hit) and bool(_VARIANT.search(text[max(prev_hit, key=lambda h: h[1])[1]:s]))
            rel_after = bool(RELATIVE_AFTER.match(LIST_TAIL.sub("", text[e:e + 70], count=1)[:40]))
            relative = n.sign == "+" or bool(RELATIVE.search(before[-40:])) or rel_after
            if relative and n.sign != "+" and not rel_after and re.search(r"\b(?:to|reach\w*)\s*$", before) \
                    and not re.search(r"\bby\b[^.]{0,12}$", before):
                relative = False                             # "improves the accuracy to 31.0%": the level reached
            # the row the number belongs to: the nearest named row before it (else the first named after it)
            prev = [h for h in hits if h[1] <= s]
            near = [max(prev, key=lambda h: h[1])[2]] if prev else [min(hits, key=lambda h: h[0])[2]]
            name = near[0]["name"].lower()
            cand_rows = [h[2] for h in hits if h[2]["name"].lower() == name]
            stated = [r for r in cand_rows if r["conds"] and any(_tokens(c) <= sent_words for c in r["conds"])]
            if stated:
                cand_rows = stated
            pool = [(r, x) for r in cand_rows for x in r["cells"]]
            # a change ("+2.38", "+483.10%") is compared only with a change, a level only with a level
            pool = [(r, x) for r, x in pool if (x["cell"].value.sign == "+") == relative]
            if n.decimals == 0:                              # "50% noise", "2 runs": settings, not reported results
                pool = [(r, x) for r, x in pool if x["cell"].value.decimals == 0]
            elif any(x["cell"].value.decimals > 0 for _, x in pool):   # "27.66%" is a result, not the "1%" setting
                pool = [(r, x) for r, x in pool if x["cell"].value.decimals > 0]
            if not pool:
                _trace(text, text[s:e], "empty_pool")
                continue
            if n.decimals == 0 and re.match(r"\s*(?:epochs?|iterations?|steps?|runs?|seeds?|layers?|heads?|samples?|shots?)\b",
                                            text[e:e + 20], re.I):
                skipped["anchor:setting_count"] += 1
                _trace(text, text[s:e], "setting_count")        # "within only 24 epochs": a training setting
                continue
            nxt = re.match(r"\s*([A-Za-z][\w-]*)", text[e:e + 25])
            word = nxt.group(1).lower() if nxt else ""
            if word and len(word) >= 3 and word not in UNIT_WORDS and not any(_tokens(word) & (x["col"] | x["group"])
                                                                         for _, x in pool):
                skipped["anchor:count_noun"] += 1
                _trace(text, text[s:e], "count_noun")           # "10 iterations", "18,000 dialogues": a count, not a cell
                continue
            # score every cell of the named row(s) by the context the sentence shares with it: column header words,
            # group (dataset/setting) words and the table caption (which often names the dataset of the table)
            scored = []
            timed = re.match(r"\s*(?:ms|s|sec|secs|seconds?|min|mins|minutes?|h|hrs?|hours?)\b", text[e:e + 12], re.I)
            for r, x in pool:
                if named_tables and r["table"].number is not None and str(r["table"].number) not in named_tables:
                    continue                                 # "most bottom row in Table 2": not a cell of Table 1
                if timed and not (x["col"] & TIME_WORDS):
                    continue                                 # "0.44 s" is a time, not the "Validation" accuracy
                col = len(x["col"] & sent_words)
                grp = len(x["group"] & sent_words)
                cap = len(x["caption"] & sent_words)
                in_table = [y for y in r["cells"]]
                single = len(in_table) == 1
                if col == 0 and not single and (len({tuple(sorted(y["col"])) for y in in_table}) > 1 or cap < 2):
                    continue                                 # the sentence names no metric column (nor the table topic)
                twins = [y for y in in_table if col and (y["col"] & sent_words) == (x["col"] & sent_words)]
                if len({tuple(sorted(y["group"])) for y in (twins if col else in_table)}) > 1 and grp == 0:
                    continue                                 # the named column repeats per dataset/setting, none named
                if not _direction_ok(x.get("label") or "", text):
                    continue                                 # "Tarn → Brittany" is not "Brittany-to-Tarn"
                scored.append((2 * col + 2 * grp + min(cap, 2), r, x, col > 0 or cap > 0))
            rescued = None
            if not scored:
                rescued = _typo_rescue(n, pool, agree, text, s, e, max((h[1] for h in hits if h[1] <= s), default=None))
                if rescued is None:
                    skipped["anchor:no_column_named"] += 1
                    _trace(text, text[s:e], "no_column_named")
                    continue
                scored = [(0, rescued[0], rescued[1], True)]
            top = max(sc for sc, _, _, _ in scored)
            best = [(r, x) for sc, r, x, _ in scored if sc == top]
            if len({r["table"].table_id for r, _ in best}) > 1:      # same row in two tables: the caption naming
                caps = [len(x["caption"] & sent_words) for _, x in best]   # more of the sentence (its dataset) wins
                best = [b for b, k in zip(best, caps) if k == max(caps)]
            named = {id(x["cell"]) for _, _, x, ok in scored if ok}
            hit = [(r, x) for r, x in best if agree(n, x["cell"].value)]
            elsewhere = [x for _, x in pool if agree(n, x["cell"].value)]
            if hit:
                r, x = hit[0]
                verdict = "match"
            elif variant and not stated:                   # "OBD with the adversarial label" names the row itself
                skipped["anchor:variant"] += 1
                _trace(text, text[s:e], "variant")              # "ResNet-50 with CutOut: 41.3%": not the plain row
                continue
            elif len({id(x["cell"]) for _, x in best}) == 1:
                r, x = best[0]
                # "96.06%, 46.12% and 50.55% in MNIST, CIFAR-10 and ...": several values for several datasets
                common = set.intersection(*[set(y["group"]) for y in r["cells"]]) if r["cells"] else set()
                named_groups = {frozenset(y["group"] - common) for y in r["cells"]
                                if y["group"] - common and (y["group"] - common) <= sent_words}
                if len(named_groups) > 1 and n_decimal_values > 1:
                    skipped["anchor:several_datasets"] += 1
                    _trace(text, text[s:e], "several_datasets")
                    continue
                if id(x["cell"]) not in named:               # a mismatch needs the metric or the table topic named
                    rescued = _typo_rescue(n, pool, agree, text, s, e, max((h[1] for h in hits if h[1] <= s), default=None))
                    if rescued is None:
                        skipped["anchor:context_too_thin"] += 1
                        _trace(text, text[s:e], "context_too_thin")
                        continue
                    r, x = rescued
                cv = x["cell"].value
                if n.decimals == 0 and SPLIT_AFTER.search(text[e:e + 45]) and not SPLIT_AFTER.search(" ".join(x["cell"].col_header)):
                    skipped["anchor:split_count"] += 1
                    _trace(text, text[s:e], "split_count")       # "18,000 dialogues for training" vs the dataset total
                    continue
                if n.decimals == 0 and (n.value < 10 or len(str(int(abs(n.value)))) != len(str(int(abs(cv.value))))):
                    skipped["anchor:integer_setting"] += 1
                    _trace(text, text[s:e], "integer_setting")   # "1% of the labels" vs a cell: a setting, not a misprint
                    continue
                verdict = "unique" if len(scored) == 1 else "best"
            else:
                rescued = _typo_rescue(n, pool, agree, text, s, e, max((h[1] for h in hits if h[1] <= s), default=None))
                if rescued is None:
                    skipped["anchor:ambiguous_cell"] += 1
                    _trace(text, text[s:e], "ambiguous_cell")     # several cells fit equally: no claim either way
                    continue
                r, x = rescued
                verdict = "typo"
            t, c = r["table"], x["cell"]
            header = next((h for h in reversed(c.col_header or []) if len(re.findall(r"[A-Za-z]", h)) >= 2),
                          c.col_header[-1] if c.col_header else "")
            cell = _cell_claim(t, c, r["name"], header)
            if x.get("label"):
                cell["table"]["row_label"] = x["label"]
            boxes = sent.boxes(s, e)
            page, bbox = boxes[0] if boxes else (sent.page, None)
            claim = {
                "record_kind": "text", "source": "anchor", "page": page, "bbox": bbox, "boxes": boxes,
                "value_text": text[s:e], "_num": n, "percent_context": False,
                "section_kind": sent.section_kind, "section_title": sent.section_title,
                "evidence": text.strip(), "evidence_span": [s, e], "block": sent.block,
                "markers": {"bound": None, "aggregate": None}, "table_ref": t.table_id,
                "metric": dict(cell["metric"]), "model": dict(cell["model"], how="sentence"),
                "dataset": dict(cell["dataset"]) if cell["dataset"] else None, "dataset_multi": False,
                "split": None, "conf": 0.8 if verdict != "best" else 0.6, "role": "absolute_result", "conditions": [],
                "caveats": ["Ngữ cảnh (cột, nhóm) lấy từ chính bảng của bài"],
                "_pinned": cell, "_pinned_src": c, "_group_key": tuple(sorted(x["group"] & sent_words)),
                "_pin_reason": (f"Câu nêu “{r['name']}” và “{header or 'cột'}”"
                                + (f" / “{' / '.join(c.groups)}”" if c.groups else "")
                                + f": ô tương ứng ở {t.label}, hàng “{x.get('label') or c.row_label}”"
                                + (f", cột “{header}”" if r.get("axis") == "col" else "")),
            }
            if rescued is not None:
                verdict = "typo"
                claim["_pin_reason"] = (f"Câu nêu “{r['name']}”; trong hàng này không ô nào bằng {text[s:e]}, chỉ một ô "
                                        f"giống bản gõ nhầm của nó: {t.label}, hàng “{x.get('label') or c.row_label}”, "
                                        f"cột “{header}”")
            if verdict in ("best", "typo"):
                claim["_force_b"] = True
                if verdict == "best":
                    claim["_pin_reason"] += " (ô khớp ngữ cảnh nhất trong nhiều ô)"
            if verdict != "match" and elsewhere:
                o = elsewhere[0]["cell"]
                claim["_pin_reason"] += (f"; giá trị {text[s:e]} có ở ô khác (cột “{' / '.join(o.col_header)}”"
                                         + (f", nhóm “{' / '.join(o.groups)}”" if o.groups else "") + ") – ngữ cảnh khác")
            if verdict != "match" and near_miss(n, c.value, 1, 1):
                claim["_pin_reason"] += "; hai số chỉ lệch kiểu gõ nhầm"
            claim["_verdict"] = verdict
            sent_claims.append((claim, cell))
        # a sentence that lists several values for one row ("68.0 and 74.0 mAP at 24 and 48 epochs", "96.06%, 46.12%
        # and 50.55% in MNIST, CIFAR-10 and ...") cannot be read value by value: keep its matches, drop its mismatches
        per_cell = Counter(id(cl["_pinned_src"]) for cl, _ in sent_claims)
        groups_named = {g for cl, _ in sent_claims for g in [cl["_group_key"]] if g}
        for cl, cell in sent_claims:
            ambiguous = per_cell[id(cl["_pinned_src"])] > 1 or len(groups_named) > 1
            if cl["_verdict"] != "match" and ambiguous:
                skipped["anchor:list_ambiguous"] += 1
                _trace(text, text[s:e], "list_ambiguous")
                continue
            texts.append(cl)
            cells.append(cell)
    return texts, cells, skipped
