"""Text helpers: layout groups, value/citation extraction, numeric parsing, sections."""
import math
import re
import unicodedata

ENT_TYPES = ["MODEL", "DATASET", "METRIC", "VALUE", "SPLIT", "CITATION"]
HEAD_TYPES = ["MODEL", "DATASET", "METRIC", "SPLIT"]           # slots of a VALUE
CORE_RELS = {t: f"{t}_VALUE" for t in HEAD_TYPES}
ROLES = ["absolute_result", "relative_change", "hyperparameter", "definition", "pagination", "other"]

# word token-type scheme (fed to LUKE token_type_ids): layout_group * N_TAGS + tag
N_TAGS = 8          # 0 none, 1..6 = ENT_TYPES (dictionary / regex / candidate type), 7 = target VALUE
N_LAYOUT = 6        # 0 body/other, 1 table, 2 caption, 3 heading/title, 4 abstract/keywords, 5 equation/figure
N_TOKEN_TYPES = N_TAGS * N_LAYOUT
TAG_OF = {t: i + 1 for i, t in enumerate(ENT_TYPES)}
TAG_TARGET = 7

SKIP_ALL_REGIONS = {"references", "header_footer", "author"}
SKIP_VALUE_REGIONS = {"heading", "title", "equation_line", "figure_body"}


def layout_group(layout_label, region):
    lab = (layout_label or "").lower()
    reg = (region or "").lower()
    if "table" in lab:
        return 1
    if "caption" in lab:
        return 2
    if reg in ("heading", "title") or "heading" in lab or lab == "title":
        return 3
    if "abstract" in lab or "keyword" in lab:
        return 4
    if reg in ("equation_line", "figure_body") or "equation" in lab or "figure" in lab:
        return 5
    return 0


def token_type(layout_g, tag):
    return int(layout_g) * N_TAGS + int(tag)


def nfkc(s):
    s = unicodedata.normalize("NFKC", s or "")
    return s.replace("−", "-").replace("–", "-").replace("‐", "-").replace("‑", "-")


def norm_key(s):
    return re.sub(r"[^a-z0-9]+", "", nfkc(s).lower())


# ---------------------------------------------------------------- value / citation regex
_NUM = r"(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)(?:[eE][+\-]?\d+)?"
DEFAULT_VALUE_PATTERNS = [
    ("value:mean_uncertainty", rf"(?<![\w.,/+\-])[+\-]?{_NUM}\s*(?:%\s*)?(?:±|\+/-|\\pm)\s*[+\-]?{_NUM}(?:\s*%)?"),
    ("value:number_unit", rf"(?<![\w.,/+\-])[+\-]?{_NUM}\s*(?:%|percent|ms|s|fps|dB|GB|MB|M|K|B)(?![\w./])"),
    ("value:speedup", rf"(?<![\w.,/+\-])[+\-]?{_NUM}\s*[×x](?![\w./])"),
    ("value:decimal", r"(?<![\w.,/+\-])[+\-]?(?:\d+\.\d+|\.\d+)(?:[eE][+\-]?\d+)?(?![\w./])"),
    ("value:scientific_e", r"(?<![\w.,/+\-])[+\-]?\d+[eE][+\-]?\d+(?![\w./])"),
    ("value:integer", r"(?<![\w.,/+\-])[+\-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?![\w./])"),
]
DEFAULT_CITATION_PATTERNS = [
    ("citation:numeric_brackets",
     r"\[\s*[1-9]\d{0,3}(?:\s*[-–—]\s*[1-9]\d{0,3})?(?:\s*[,;]\s*[1-9]\d{0,3}(?:\s*[-–—]\s*[1-9]\d{0,3})?)*\s*\]"),
]


class Extractors:
    """Regexes for VALUE / CITATION / METRIC / SPLIT patterns (taken from DIC when present)."""

    def __init__(self, value_patterns=None, citation_patterns=None, other_patterns=None):
        self.value = [(i, re.compile(r)) for i, r in (value_patterns or DEFAULT_VALUE_PATTERNS)]
        self.citation = [(i, re.compile(r)) for i, r in (citation_patterns or DEFAULT_CITATION_PATTERNS)]
        self.other = [(lab, i, re.compile(r, f)) for lab, i, r, f in (other_patterns or [])]

    def _best(self, pats, text):
        best = None
        for pid, rx in pats:
            for m in rx.finditer(text):
                if best is None or (m.end() - m.start()) > (best[2] - best[1]):
                    best = (pid, m.start(), m.end())
        return best

    def value_in(self, text):
        t = text.replace("−", "-")
        b = self._best(self.value, t)
        return None if b is None else (b[0], text[b[1]:b[2]])

    def citation_in(self, text):
        b = self._best(self.citation, text)
        return None if b is None else (b[0], text[b[1]:b[2]])

    def word_tag(self, word):
        """Cheap per-word tag used as a soft feature (VALUE / CITATION regex)."""
        if self.citation_in(word):
            return "CITATION"
        if re.search(r"\d", word) and self.value_in(word):
            return "VALUE"
        return None


def clean_entity_text(etype, words_text, ext=None):
    """Teacher entity text is a sub-span of the joined words; reproduce it."""
    t = words_text
    if ext is not None:
        if etype == "VALUE":
            m = ext.value_in(t)
            if m:
                return m[1].strip()
        if etype == "CITATION":
            m = ext.citation_in(t)
            if m:
                return m[1].strip()
    t = re.sub(r"^[\s\(\[\{\"'“‘,;:]+", "", t)
    t = re.sub(r"[\s\)\]\}\"'”’,;:.]+$", "", t)
    if t.count("(") > t.count(")"):
        t = t + ")" if words_text.rstrip(",;:.").endswith(")") else t
    return t or words_text


# ---------------------------------------------------------------- numeric parsing
_NUM_RX = re.compile(r"[+\-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+\-]?\d+)?")


def parse_numeric(text):
    t = nfkc(text).replace(",", "") if re.search(r"\d,\d{3}", nfkc(text)) else nfkc(text)
    t = t.replace("\\pm", "±").replace("+/-", "±")
    out = {"value": None, "unit": "", "std": None, "decimals": 0, "sign_explicit": False,
           "normalized": None, "scale": "raw", "tolerance": None}
    m = _NUM_RX.search(t)
    if not m:
        return out
    s = m.group(0)
    try:
        v = float(s)
    except ValueError:
        return out
    rest = t[m.end():]
    mant = s.lstrip("+-").split("e")[0].split("E")[0]
    dec = len(mant.split(".")[1]) if "." in mant else 0
    out.update(value=v, decimals=dec, sign_explicit=s[:1] in "+-")
    mm = re.match(r"\s*(%?)\s*±\s*([+\-]?(?:\d+(?:\.\d+)?|\.\d+))", rest)
    if mm:
        try:
            out["std"] = float(mm.group(2))
        except ValueError:
            pass
        if mm.group(1):
            out["unit"] = "%"
    sci = re.match(r"\s*(?:×|x|\\times)\s*10\s*\^\s*\{?([+\-]?\d+)\}?", rest)
    if sci:
        v = v * (10 ** int(sci.group(1)))
        out["value"] = v
    elif re.match(r"\s*(?:%|percent)", rest) or "%" in t[m.end():m.end() + 3]:
        out["unit"] = "%"
    elif re.match(r"\s*[×x](?![a-zA-Z])", rest):
        out["unit"] = "×"
    else:
        um = re.match(r"\s*(ms|s|fps|dB|GB|MB|KB|M|K|B|h|min)\b", rest)
        if um:
            out["unit"] = um.group(1)
    if out["unit"] == "%":
        out["scale"] = "percent"
    elif out["unit"] == "×":
        out["scale"] = "factor"
    elif 0.0 <= abs(v) <= 1.0 and dec > 0:
        out["scale"] = "fraction"
    elif 1.0 < abs(v) <= 100.0 and dec > 0:
        out["scale"] = "percent_implicit"
    out["normalized"] = out["value"]
    out["tolerance"] = 0.5 * (10 ** (-dec)) + 1e-9
    return out


def is_single_number(text):
    t = nfkc(text)
    nums = _NUM_RX.findall(t.replace("±", " "))
    if "±" in t:
        return len(nums) <= 2
    return len(nums) == 1


# ---------------------------------------------------------------- sections
_SEC_RX = re.compile(r"^\s*(?:\d+(?:\.\d+)*\.?|[IVX]+\.|[A-Z]\.)\s+[A-Z]")
_SEC_WORDS = ("abstract", "introduction", "related work", "background", "method", "methodology", "approach",
              "experiment", "experiments", "evaluation", "results", "discussion", "conclusion", "conclusions",
              "references", "acknowledg", "appendix", "dataset", "datasets", "implementation", "analysis",
              "ablation", "setup", "experimental")


def section_kind(title):
    t = (title or "").lower()
    for key, kind in (("abstract", "abstract"), ("introduc", "introduction"), ("related", "related_work"),
                      ("background", "background"), ("conclu", "conclusion"), ("discussion", "discussion"),
                      ("experiment", "experiment"), ("result", "experiment"), ("evaluat", "experiment"),
                      ("ablation", "experiment"), ("analysis", "experiment"), ("setup", "experiment"),
                      ("dataset", "data"), ("data", "data"), ("method", "method"), ("approach", "method"),
                      ("model", "method"), ("architecture", "method"), ("implementation", "method"),
                      ("reference", "references"), ("appendix", "appendix")):
        if key in t:
            return kind
    return "other"


def looks_like_heading(text):
    t = text.strip()
    if len(t) < 3 or len(t) > 120:
        return False
    if _SEC_RX.match(t):
        return True
    low = t.lower()
    return any(low.startswith(w) for w in _SEC_WORDS) and len(t.split()) <= 8


def safe_float(x, default=0.0):
    try:
        f = float(x)
        return default if math.isnan(f) else f
    except (TypeError, ValueError):
        return default
