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
from .numbers import Number, find_numbers, is_year, near_miss, one_digit_off

STOP = {
    "the", "of", "and", "on", "in", "for", "with", "to", "a", "an", "by", "at", "is", "are", "as", "or", "vs",
    "our", "ours", "method", "methods", "model", "models", "result", "results", "score", "scores", "value", "values",
    "table", "test", "mean", "avg", "average", "all", "total", "best", "performance", "metric", "metrics", "set",
    "data", "dataset", "datasets", "task", "tasks", "setting", "baseline", "proposed", "approach", "we", "it",
}
GENERIC_NAMES = {"ours", "our", "baseline", "proposed", "average", "mean", "total", "all", "overall", "full",
                 "default", "none", "random", "oracle", "upper bound", "lower bound", "gain", "improvement"}
# pg-consistency-2.0 Phase 2b switches (kept for ablation runs)
SEMANTICS = True          # table_semantics roles: configuration rows, metric/dataset columns, aggregate columns
VARIANT_PINS = True       # Phase 5: a mismatch is pinned only to the variant row the sentence names
CANDIDATE_FIXES = False   # "Tab. 4a" names Table 4; a name broken at a line end ("MNv4- Conv-M"). Off: +1 caught on
                          # Test_Matcher v2 but +3 false findings on clean synthetic papers (49 -> 52), see
                          # docs/consistency_redesign/IMPLEMENTATION_LOG.md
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
    return {V.norm(n) for n in own_method_raw(sents)}


def own_method_raw(sents) -> set[str]:
    """Same as own_method_names, as printed ("PQ-SAM")."""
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
    return {n for n in out if len(re.findall(r"(?<![\w-])" + re.escape(n) + r"(?![\w])", body)) >= 4}


# ---- abbreviations of this paper: "linear regression (LR)", "annualized rate of return (ARR)" -------------------------
ABBR_DEF = re.compile(r"\(\s*(?P<sf>[A-Za-z][\w@+&./-]{0,9}?)s?\s*[;,)]")


def _long_form(sf: str, words: list[str]) -> str | None:
    """Schwartz & Hearst (2003): the shortest run of words before the brackets whose letters spell the short form,
    every word-initial letter of the short form at the start of a word."""
    lf = " ".join(words)
    s, l = len(sf) - 1, len(lf) - 1
    while s >= 0:
        c = sf[s].lower()
        if not c.isalnum():
            s -= 1
            continue
        while l >= 0 and (lf[l].lower() != c or (s == 0 and l > 0 and lf[l - 1].isalnum())):
            l -= 1
        if l < 0:
            return None
        l -= 1
        s -= 1
    start = lf.rfind(" ", 0, l + 1) + 1
    out = lf[start:].strip(" ,;:")
    n_words = len(out.split())
    if not out or n_words > min(len(sf) + 5, 2 * len(sf)) or len(out) <= len(sf) or sf.lower() in out.lower().split():
        return None
    return out


def abbreviations(sents) -> dict[str, str]:
    """short form -> long form, both as printed, for the abbreviations the paper defines in brackets."""
    out = {}
    for s in sents:
        if s.section_kind in ("references",):
            continue
        for m in ABBR_DEF.finditer(s.text):
            sf = m.group("sf").rstrip("./-")
            if len(sf) < 2 or not re.search(r"[A-Z]", sf) or sf.lower() in ("ours", "e.g", "i.e", "cf", "see", "et al"):
                continue
            before = re.split(r"[.;:(\[]", s.text[:m.start()])[-1]
            words = [w for w in before.split() if w]
            if not words:
                continue
            lf = _long_form(sf, words[-min(len(words), 2 * len(sf) + 2):])
            if lf and not re.search(r"\d{4}|et al", lf):
                out.setdefault(sf, lf)
    return out


def _expand(text: str, abbr: dict, long: bool = True) -> str:
    """The text plus the other form of each abbreviation it uses, so a header "ARR" also gives "annualized ...
    return". For a sentence (long=False) only the short form is added: the long form of "SRT" would add words
    ("source", "relation", "target") that then match other columns."""
    if not abbr or not text:
        return text
    extra = []
    low = text.lower()
    for sf, lf in abbr.items():
        if re.search(r"(?<![\w-])" + re.escape(sf) + r"(?![\w])", text):
            if long:
                extra.append(lf)
        elif lf.lower() in low:
            extra.append(sf)
    return text + (" " + " ".join(extra) if extra else "")


def _alias_regex(name: str, proper=frozenset(), abbr: dict | None = None) -> re.Pattern | None:
    """_name_regex plus the paper's other spellings of the name: "NonLinCTFA + LR" is also "NonLinCTFA with linear
    regression"; "Rate-Distortion Explanation" is also "RDE"."""
    abl = ABLATION_RE.match(name or "")
    if abl:                                          # "No motion comp." <- "disabling motion compensation"
        words = [w for w in re.split(r"[\s\-‐–]+", abl.group("rest")) if w]
        if words:
            body = r"\s+".join(re.escape(w[:-1]) + r"\w*" if w.endswith(".") else re.escape(w) for w in words)
            return re.compile(r"(?<![\w-])(?:without|w/o|disabling|disable[sd]?|removing|remov(?:e|ed|es)|no|dropping)"
                              r"\s+(?:the\s+)?" + body + r"(?![\w])", re.I)
    if re.fullmatch(r"(?i)baselines?", (name or "").strip()):   # "the Waymo-trained baseline", "the baseline model"
        return re.compile(r"\bthe\s+(?:[\w-]+\s+){0,2}?baseline\b", re.I)
    base = _name_regex(name, proper)
    abbr = abbr or {}
    variants = set()
    toks = re.split(r"(\s*\+\s*|\s+)", name)
    swapped = [abbr.get(t, t) for t in toks]
    if swapped != toks:
        variants.add("".join(swapped))
    if "+" in name:
        for v in [name] + list(variants):
            variants.add(re.sub(r"\s*\+\s*", " with ", v))
    lfs = {lf.lower(): sf for sf, lf in abbr.items()}
    if name.lower() in lfs:
        variants.add(lfs[name.lower()])
    alts = [base.pattern] if base else []
    for v in variants:
        parts = [re.escape(p) for p in re.split(r"[\s\-‐–]+", v) if p]
        if parts and len(v) >= 2:
            alts.append(r"(?<![\w-])" + r"[\s\-‐–]?".join(parts) + r"(?![\w])")
    if not alts:
        return None
    if base is not None and len(alts) == 1:
        return base
    if base is None and not (name.lower() in lfs):
        return None                                    # only a name that already looks like a method gets variants
    return re.compile("|".join(f"(?:{a})" for a in alts), re.I)


def proper_names(sents) -> set[str]:
    """Capitalised one-word names used mid-sentence at least twice (Videoshop, Generalize): names of this paper."""
    cnt = Counter()
    for s in sents:
        for m in re.finditer(r"(?<=[a-z,;:)] )([A-Z][a-z]{3,}[a-z0-9]*)(?![\w-])", s.text):
            cnt[m.group(1)] += 1
    return {w for w, n in cnt.items() if n >= 2}


# metric spellings in headers and in sentences (general, not paper-specific); each side is expanded with the other
METRIC_SYNONYMS = {
    "rsum": {"sum", "recall"}, "acc": {"accuracy"}, "ft": {"fine-tuning", "finetuning", "fine", "tuning"},
    "lp": {"linear", "probing"}, "sil": {"silhouette"}, "fn": {"false", "negative"}, "fp": {"false", "positive"},
    "tn": {"true", "negative"}, "tp": {"true", "positive"}, "err": {"error"}, "auc": {"area"},
    "mos": {"rating", "opinion"}, "rating": {"realism", "score"}, "ap": {"precision"}, "ar": {"recall"},
    "par-2": {"par", "par-2"}, "#solved": {"solve", "solved"}, "solved": {"solve"},
}


def _synonyms(tokens: set[str]) -> set[str]:
    out = set(tokens)
    for t in tokens:
        out |= METRIC_SYNONYMS.get(t, set())
    return out


TIME_WORDS = {"time", "times", "runtime", "latency", "overhead", "s", "sec", "second", "ms", "min", "minute", "hour",
              "hrs", "h", "speed", "duration", "training", "inference", "cpu", "wall-clock", "wallclock"}

SPLIT_AFTER = re.compile(r"(?:for|in|of)\s+(?:the\s+)?(?:training|validation|testing|test|train|val|dev)\b|"
                         r"\b(?:training|validation|test)\s+(?:set|split|samples?|images?)\b", re.I)
CITE_BRACKETS = re.compile(r"\[(?:[\d,\s–-]+|CITE)\]")          # "[12]" (PDF) or "[CITE]" (LaTeX parse)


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
    body = (r"[\s\-‐–]{0,2}" if CANDIDATE_FIXES else r"[\s\-‐–]?").join(parts)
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


def _transposed(t, own: set | frozenset = frozenset()) -> bool:
    """Methods in columns: the label column is headed Dataset / Benchmark / Task (e.g. "Datasets | Steps | LSTM | VNN").
    Not when a label column is headed Method/Model, when the paper's own method is a row label, or when the column
    heads are metrics ("ARR", "L2 ↓", "PSNR ↑")."""
    heads = {h for c in t.cells for h, _ in (c.label_parts or [])} | {c.label_header for c in t.cells if c.label_header}
    if not any(V.DATASET_HEADER_RE.match((h or "").strip()) for h in heads):
        return False
    if any(V.MODEL_HEADER_RE.match((h or "").strip()) for h in heads):
        return False
    if own and any(V.norm(_name_of(c.row_label or "")[0]) in own for c in t.cells):
        return False
    lead = _lead_cells(t)
    cols = {c.col_header[-1] for c in t.cells if c.col_header and c not in lead.values()}
    named = [h for h in cols if _name_regex(_name_of(h)[0]) is not None and not re.search(r"[↑↓]", h)
             and not _METRIC_ANY.search(h)]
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


def _config_regex(cfg: str) -> re.Pattern | None:
    """A training configuration ("L+C+O", "C,L,O365") as the sentence prints it: the exact parts, in order, any spaces
    around the joiners, case-sensitive. A single short part ("L") or a plain word ("Single") is not looked for: in a
    sentence it is an ordinary word, not the row."""
    cfg = (cfg or "").strip()
    if len(cfg) < 2 or re.fullmatch(r"[A-Za-z]+", cfg):
        return None
    parts = re.split(r"\s*([+,&])\s*", cfg)
    body = "".join(r"\s*" + re.escape(p) + r"\s*" if p in "+,&" else re.escape(p) for p in parts)
    return re.compile(r"(?<![\w+])" + body + r"(?![\w+])")


ABLATION_RE = re.compile(r"^\s*(?:no|w/o|without|[-−–]|remove|removing)\s+(?P<rest>[A-Za-z].{2,40})$", re.I)
OURS_ONLY = re.compile(r"^\s*(?:ours|our\s+(?:method|model|approach|framework)|(?:the\s+)?proposed(?:\s+(?:method|model|approach))?)\s*$", re.I)


def build_rows(tables, own: set | frozenset = frozenset(), proper: set | frozenset = frozenset(),
               abbr: dict | None = None, own_raw: set | frozenset = frozenset(), sem: dict | None = None) -> list[dict]:
    """Entities with their numeric cells. An entity is a method named by a row label, or, in a transposed table, by
    a column header. For each cell: `metric` = the words of the column line closest to the cell (or the row label
    when the entity is a column), `group` = the upper header lines and group labels (dataset / setting).
    `abbr` (abbreviations of the paper) adds the other spelling of names and header words; `own_raw` (the names the
    paper gives its method) also names a row labelled just "Ours" / "Proposed".
    `sem` (table_id -> schema.TableRecord, table_semantics.annotate): a training-configuration row is found only by
    its configuration as printed ("L+C+O"), never as a method name; a column the semantics read as a metric, dataset,
    aggregate or category is never taken for a method column."""
    from .table_semantics import MARKERS, column_tokens
    rows: dict[tuple, dict] = {}
    sem = sem or {}
    srows = {(tid, r.row): r for tid, rec in sem.items() for r in rec.rows}
    scols = {(tid, c.col): c for tid, rec in sem.items() for c in rec.columns}
    stoks = {k: column_tokens(c) for k, c in scols.items()}
    cur_proper = [frozenset()]
    abbr = abbr or {}

    def add(t, key, label, c, metric_text, group_text, row_label=None):
        name, conds = _name_of(label or "")
        if key[1] == "row" and re.fullmatch(r"\s*(?:" + _METRIC_ANY.pattern + r")\s*[↑↓]?\s*", name, re.I):
            return                                     # a row labelled "MSE" / "PSNR ↑": metrics in rows, not a method
        ri, ci = srows.get((t.table_id, c.row)), scols.get((t.table_id, c.col))
        role = None
        if key[1] == "col" and ci is not None and ci.role in ("metric", "aggregate_metric", "evaluation_dataset",
                                                              "condition"):
            return                                     # "PA-MPJPE" under "3DPW": a measure, not a method column
        if key[1] == "row" and ri is not None and ri.role == "training_configuration":
            role = "training_configuration"
            if ri.training_configuration.method == "ablation":
                rx = _alias_regex(name, cur_proper[0], abbr)     # "w/o X" <- "without X": the ablation row itself
            else:
                rx = _config_regex(ri.training_configuration.value)
        else:
            rx = _alias_regex(name, cur_proper[0], abbr)
        if rx is None:
            return
        weak = bool(ABLATION_RE.match(name or "")) or bool(re.fullmatch(r"(?i)baselines?", (name or "").strip()))             or (name in cur_proper[0] and name not in proper and _name_regex(name) is None)
        r = rows.setdefault(key, {"table": t, "name": name, "conds": conds, "rx": rx, "cells": [], "axis": key[1],
                                  "weak": weak, "role": role,
                                  "model": ri.model if (role and ri is not None) else None})
        r["cells"].append({"cell": c, "col": _synonyms(_tokens(_expand(metric_text, abbr))), "group": _tokens(_expand(group_text, abbr)),
                           "caption": _tokens(t.caption), "label": row_label or label,
                           "sem_col": ci if key[1] == "row" else None, "sem_row": ri,
                           "sem_tokens": stoks.get((t.table_id, c.col), set()) if key[1] == "row" else set()})

    for t in tables:
        labels = _row_labels(t)
        transposed = _transposed(t, own)
        # "PQ-SAM reaches ..." for a table whose row is labelled "Ours": the paper's own name is that row
        own_row_named = any(V.norm(_name_of(lb or "")[0]) in own for lb in labels.values())
        own_alias = [] if own_row_named or transposed else sorted(own_raw)
        lead = _lead_cells(t)
        heads = {h for c in t.cells for h, _ in (c.label_parts or [])} | {c.label_header for c in t.cells if c.label_header}
        method_table = any(re.search(r"\b(?:methods?|models?|approach(?:es)?|algorithms?|systems?|networks?)\b", h or "", re.I)
                           for h in heads)
        # "Model Dataset" merged into one label header: the first word of a merged label is the method only when the
        # first header word is Model/Method ("Dataset Method" -> "CIFAR-10 FedFa" starts with the dataset)
        method_first = any(re.match(r"\s*(?:methods?|models?|approach(?:es)?|algorithms?|systems?|networks?)\b", h or "", re.I)
                           for h in heads)
        cur_proper[0] = proper if method_table else frozenset()   # "Videoshop" in a Method column; "Gradable" is a category
        # a table whose rows are categories only (instruments, subgroups: "Organ", "Female") names its rows with
        # ordinary words; then those words are the row names (the sentence says "for organ", "for the female group")
        plain = {_name_of(lb or "")[0] for lb in labels.values()}
        if not transposed and len(plain) >= 2 and not any(_name_regex(p, cur_proper[0]) for p in plain if p) \
                and all(re.fullmatch(r"[A-Za-z][A-Za-z ]{2,24}", p or "") for p in plain if p):
            cur_proper[0] = frozenset(cur_proper[0]) | {p for p in plain if p}
        for c in t.cells:
            hdr = [h for h in (c.col_header or []) if len(re.findall(r"[A-Za-z]", h)) >= 2] or list(c.col_header or [])
            label = labels.get(c.row, c.row_label)
            if c in lead.values():
                continue                                       # "Memory budget 100", "Steps 3": a setting, not a result
            if not transposed:                               # in a transposed table the row label is a dataset
                name_part, extra = label, []
                parts = [(h or "", txt) for h, txt in (c.label_parts or []) if txt]
                if sem:                                      # "• | L+C": a legend marker is not the row's name
                    parts = [p for p in parts if not re.fullmatch(r"[\s" + re.escape(MARKERS) + r"]+", p[1])]
                    if len(parts) == 1:
                        name_part = parts[0][1]
                if len(parts) >= 2:                          # "Model | Dataset" label columns: the method is one part
                    mi = next((k for k, (h, _) in enumerate(parts) if METHOD_HDR_RE.match(h.strip())), 0)
                    name_part = parts[mi][1]
                    extra = [txt for k, (_, txt) in enumerate(parts) if k != mi]
                add(t, (t.table_id, "row", name_part), name_part, c, hdr[-1] if hdr else "",
                    " ".join(hdr[:-1] + list(c.groups) + extra), row_label=label)
                ours_name, ours_conds = _name_of(name_part or "")
                if own_alias and OURS_ONLY.match(ours_name) and OURS_ONLY.match(_name_of(label or "")[0]):
                    for own_name in own_alias:
                        key = (t.table_id, "row", own_name + "|" + (label or ""))
                        add(t, key, own_name, c, hdr[-1] if hdr else "",
                            " ".join(hdr[:-1] + list(c.groups) + extra), row_label=label)
                        if key in rows:
                            rows[key]["conds"] = ours_conds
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
                                   "group": _tokens(" ".join(hdr[:-1] + list(c.groups))), "caption": _tokens(t.caption),
                                   "sem_col": scols.get((t.table_id, c.col)), "sem_row": srows.get((t.table_id, c.row)),
                                   "sem_tokens": stoks.get((t.table_id, c.col), set())})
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


_one_digit_off = one_digit_off       # kept for claim_frames and older callers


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
        # "45.6 AP" vs a "MOTA" cell
        pool = [(r, x) for r, x in pool
                if not (_metric_keys(" ".join(x["cell"].col_header or [])) and
                        not (_metric_keys(" ".join(x["cell"].col_header or [])) & said))]
        # "an IoU of 37.5%" when the row has an IoU column: not the per-class "driveable" cell next to it
        named_metric = [(r, x) for r, x in pool if _metric_keys(" ".join(x["cell"].col_header or [])) & said]
        if named_metric:
            pool = named_metric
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


def table_records(tables, vocab=None) -> dict:
    """table_id -> schema.TableRecord (empty when SEMANTICS is off)."""
    if not SEMANTICS:
        return {}
    from .table_semantics import annotate
    return {t.table_id: annotate(t, vocab) for t in tables}


def paper_rows(tables, sents, abbr: dict | None = None, sem: dict | None = None) -> list[dict]:
    """build_rows with this paper's own method names, proper nouns and abbreviations."""
    own_raw = own_method_raw(sents)
    return build_rows(tables, {V.norm(n) for n in own_raw}, proper_names(sents),
                      abbreviations(sents) if abbr is None else abbr, own_raw, sem)


VARIANT_BEFORE = re.compile(r"\b(?:integrat\w*|incorporat\w*|plug\w*|insert\w*|appl(?:y|ies|ied|ying)|add(?:s|ed|ing)?|"
                            r"equip\w*|combin\w*)\s+(?:[\w-]+\s+){0,4}?(?:into|to|in|on|with)\s+(?:the\s+)?$", re.I)
AGG_CUE = re.compile(r"\b(?:mean|average|averaged|avg|overall|across\s+(?:all\s+)?(?:the\s+)?(?:datasets|benchmarks))\b",
                     re.I)


def _short_metric_named(metric: str, text: str, s: int) -> bool:
    """A one- or two-letter metric ("B", "H", "U") is named only as printed, case-sensitive, in the clause before the
    value ("the best B of 79.6%")."""
    if not metric or len(metric) > 2 or not metric.isupper():
        return False
    clause = re.split(r"[;:]|,\s+(?:and|while|but)\b", text[max(0, s - 40):s])[-1]
    return bool(re.search(r"(?<![\w\-/.])" + re.escape(metric) + r"(?![\w\-/])", clause))


def _semantic_column(x, sent_words, text, s, table_ds_named) -> tuple[int, str | None]:
    """+1 when the sentence names the cell's column through its semantics, -1 when the column must not be used,
    0 otherwise; with the reason."""
    ci = x.get("sem_col")
    if ci is None:
        return 0, None
    if ci.role == "aggregate_metric":
        # "COCO ... 51.9" next to an "mAP" column: an aggregate is not a dataset's own result
        cue = AGG_CUE.search(text[max(0, s - 80):s + 30])
        if table_ds_named and not cue:
            return -1, "aggregate_not_named"
        mt = _tokens(str(ci.metric.value)) if ci.metric.known else set()
        if cue and (not mt or mt <= sent_words):
            return 1, "aggregate_named"                      # "the mean AP across datasets is 47.4"
        return 0, None
    if ci.role == "metric" and ci.metric.known:
        if any(_tokens(a) and _tokens(a) <= sent_words for a in ci.aliases):
            return 1, "metric_alias"
        if _short_metric_named(str(ci.metric.value), text, s):
            return 1, "short_metric"
    if ci.role == "evaluation_dataset" and ci.dataset.known and _tokens(str(ci.dataset.value)) \
            and _tokens(str(ci.dataset.value)) <= sent_words:
        return 1, "evaluation_dataset"
    return 0, None


def _variant_doubt(x, table_rows, sent_words) -> str | None:
    """Before a MISMATCH is pinned to a row: is it the right variant of its method? (Phase 5)
    The rows of the same method in the table (table_semantics identity: same base name, other descriptors) are its
    variant family. `variant_sibling_named`: the sentence states a sibling's descriptor and not this row's.
    `variant_not_named`: this row has descriptors, the sentence states none of them, and siblings exist.
    A plain row (no descriptor) of a family stays usable: it is the method itself."""
    from .table_semantics import identity_tokens
    ri = x.get("sem_row")
    if ri is None:
        return None
    base, desc = identity_tokens(ri)
    if not base:
        return None
    sibs = [identity_tokens(rj)[1] for rj in table_rows
            if rj.row != ri.row and identity_tokens(rj)[0] == base and identity_tokens(rj)[1] != desc]
    if not sibs:
        return None
    if desc & sent_words:
        return None
    if any((d - desc) & sent_words for d in sibs):
        return "variant_sibling_named"
    if desc:
        return "variant_not_named"
    return None


def anchor_claims(tables, sents, agree, vocab=None) -> tuple[list[dict], list[dict], Counter]:
    """(text claims pinned to a cell, the cells they are pinned to, skipped counts)."""
    from .checker import _FROM_TO, _VARIANT

    from .table_semantics import expand_conditions
    abbr = abbreviations(sents)
    sem = table_records(tables, vocab)
    rows = paper_rows(tables, sents, abbr, sem)
    sem_by_table = {tid: rec.rows for tid, rec in sem.items()}
    from . import cell_facts as CFacts
    facts = CFacts.build_facts(tables, sem)
    ds_tokens = {tid: [_tokens(str(c.dataset.value)) for c in rec.columns
                       if c.role == "evaluation_dataset" and c.dataset.known] for tid, rec in sem.items()}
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
        sent_words = _tokens(_expand(text, abbr, long=False))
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
            if SEMANTICS and prev_hit and not variant:
                h0 = max(prev_hit, key=lambda h: h[1])
                # "By integrating Plain-Det into Sparse RCNN ..., 46.1%": the named row with something added to it
                variant = bool(VARIANT_BEFORE.search(text[max(0, h0[0] - 60):h0[0]]))
            rel_after = bool(RELATIVE_AFTER.match(LIST_TAIL.sub("", text[e:e + 70], count=1)[:40]))
            relative = n.sign == "+" or bool(RELATIVE.search(before[-40:])) or rel_after
            if relative and n.sign != "+" and not rel_after and re.search(r"\b(?:to|reach\w*)\s*$", before) \
                    and not re.search(r"\bby\b[^.]{0,12}$", before):
                relative = False                             # "improves the accuracy to 31.0%": the level reached
            # the row the number belongs to: the nearest named row before it (else the first named after it)
            def pool_of(name):
                rows_ = [h[2] for h in hits if h[2]["name"].lower() == name]
                st_ = [r for r in rows_ if r["conds"] and any(_tokens(c) and _tokens(c) <= sent_words for c in r["conds"])]
                rows_ = st_ or rows_
                p = [(r, x) for r in rows_ for x in r["cells"]]
                # a change ("+2.38", "+483.10%") is compared only with a change, a level only with a level
                p = [(r, x) for r, x in p if (x["cell"].value.sign == "+") == relative]
                if n.decimals == 0:                          # "50% noise", "2 runs": settings, not reported results
                    p = [(r, x) for r, x in p if x["cell"].value.decimals == 0]
                elif any(x["cell"].value.decimals > 0 for _, x in p):   # "27.66%" is a result, not the "1%" setting
                    p = [(r, x) for r, x in p if x["cell"].value.decimals > 0]
                return rows_, bool(st_), p

            # the row the number belongs to: the nearest named row before it, else the first after it. A name whose
            # cells are all counts ("NDX100" heading a dataset-statistics column) cannot hold "1.30": the next one does
            order = sorted([h for h in hits if h[1] <= s], key=lambda h: -h[1]) + \
                sorted([h for h in hits if h[1] > s], key=lambda h: h[0])
            name = order[0][2]["name"].lower()
            cand_rows, stated, pool = pool_of(name)
            if n.decimals > 0 and pool and not any(x["cell"].value.decimals > 0 for _, x in pool):
                for h in order[1:]:
                    nm = h[2]["name"].lower()
                    alt = pool_of(nm)
                    if any(x["cell"].value.decimals > 0 for _, x in alt[2]):
                        name, (cand_rows, stated, pool) = nm, alt
                        break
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
            if n.decimals == 0 and "%" not in (n.unit or "") and word and len(word) >= 3 and word not in UNIT_WORDS                     and not re.match(r"\s*out\s+of\b", text[e:e + 12]) and not any(_tokens(word) & (x["col"] | x["group"])
                                                                         for _, x in pool):
                skipped["anchor:count_noun"] += 1
                _trace(text, text[s:e], "count_noun")           # "10 iterations", "18,000 dialogues": a count, not a cell
                continue
            # score every cell of the named row(s) by the context the sentence shares with it: column header words,
            # group (dataset/setting) words and the table caption (which often names the dataset of the table)
            scored = []
            timed = re.match(r"\s*(?:ms|s|sec|secs|seconds?|min|mins|minutes?|h|hrs?|hours?)\b", text[e:e + 12], re.I)
            for r, x in pool:
                if named_tables and r["table"].number is not None and str(r["table"].number) not in named_tables \
                        and not (CANDIDATE_FIXES and str(r["table"].number) in {re.match(r"\d+", n).group(0)
                                                                              for n in named_tables}):
                    continue                                 # "most bottom row in Table 2": not a cell of Table 1
                if timed and not (x["col"] & TIME_WORDS):
                    continue                                 # "0.44 s" is a time, not the "Validation" accuracy
                col = len(x["col"] & sent_words) + (1 if timed and x["col"] & TIME_WORDS else 0)
                sem_hit, sem_why = _semantic_column(x, sent_words, text, s,
                                                    any(d and d <= sent_words for d in ds_tokens.get(r["table"].table_id, [])))
                if sem_hit < 0:
                    _trace(text, text[s:e], "sem:" + sem_why)
                    continue
                x.pop("_sem_why", None)
                if sem_hit > 0 and col == 0:
                    col = 1
                    x["_sem_why"] = sem_why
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
                if r.get("weak") and not near_miss(n, cv, 1, 1) and not (cv.value and 0.77 <= n.value / cv.value <= 1.3):
                    skipped["anchor:weak_name_far"] += 1          # a row found by a looser name rule ("Organ", "No X",
                    _trace(text, text[s:e], "weak_name_far")      # "the baseline"): only a near value is a misprint
                    continue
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
            if VARIANT_PINS and verdict != "match":
                doubt = _variant_doubt(x, sem_by_table.get(r["table"].table_id, []),
                                       _tokens(_expand(expand_conditions(text), abbr, long=False)))
                if doubt:
                    skipped["anchor:" + doubt] += 1
                    _trace(text, text[s:e], doubt)               # a mismatch needs the right variant row
                    continue
            fact = facts.get((r["table"].table_id, x["cell"].row, x["cell"].col))
            if verdict != "match" and fact is not None:
                fw = _tokens(_expand(expand_conditions(text), abbr, long=False))
                why = CFacts.gate(fact, facts, fw, n, agree, typo=verdict == "typo" or rescued is not None)
                if why:
                    skipped["anchor:" + why] += 1
                    _trace(text, text[s:e], why)                 # the cell is not the one compatible fact
                    continue
            t, c = r["table"], x["cell"]
            header = next((h for h in reversed(c.col_header or []) if len(re.findall(r"[A-Za-z]", h)) >= 2),
                          c.col_header[-1] if c.col_header else "")
            cell = _cell_claim(t, c, r["name"], header)
            if x.get("label"):
                cell["table"]["row_label"] = x["label"]
            if fact is not None:
                cell["cell_fact"] = fact.to_dict()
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
            claim["_pin_method"] = ("semantic:" + x["_sem_why"]) if x.get("_sem_why") else \
                ("config_row" if r.get("role") == "training_configuration" else "token")
            if r.get("role") == "training_configuration":
                claim["_pin_reason"] += " (hàng là cấu hình huấn luyện, không phải tên model)"
            if fact is not None:
                claim["_pin_reason"] += f". Ô so sánh: {fact.ref()}"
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
