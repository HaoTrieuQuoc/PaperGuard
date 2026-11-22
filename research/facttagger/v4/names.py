"""Model A (v4) step 1: name-like candidates in a sentence (capitalised / ALL-CAPS / mixed-case / digit-letter tokens)
and the features a classifier needs to say Model / Dataset / Metric / None.

No test paper is ever read here. `assert_not_test(ids)` guards every training / vocabulary entry point.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
LP = HERE.parents[1] / "datasets" / "LatexPDF_v1"
TYPES = ["None", "Model", "Dataset", "Metric"]

CITE = re.compile(r"\[(?:CITE|[\d,\s–-]+)\]")
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9@.+\-/_']*[A-Za-z0-9%]|[A-Za-z0-9]")
NUMBER_ONLY = re.compile(r"^[\d.,%+\-]+$")
# capitalised words that are ordinary English at a sentence start / after punctuation, or document references
COMMON = set("""the a an we our in on at as for of and or but if when while since although however moreover furthermore
additionally finally first second third then thus therefore this that these those it its they their there here also
table figure fig figs tab sec section eq equation appendix algorithm alg step ours based using compared results result
specifically notably overall interestingly similarly instead besides unlike following given both each all most some
note see recall let to by with from without under over between among across during after before one two three four five
six seven eight nine ten no not only even still yet now once with while where which who what why how can may might should
would could will is are was were be been being has have had do does did such like than very more less many much few
average mean best worst higher lower larger smaller state art sota ablation experiment experiments evaluation dataset
datasets benchmark benchmarks metric metrics model models method methods baseline baselines approach approaches
performance accuracy score scores""".split())
MONTHS = set("january february march april may june july august september october november december".split())
SEP = re.compile(r"^[ \-]$")


def assert_not_test(ids) -> None:
    sp = json.load(open(LP / "splits.json", encoding="utf-8"))
    bad = set(ids) & set(sp["test"])
    assert not bad, f"test papers must never enter the model: {sorted(bad)[:3]}"


def is_namelike(tok: str, first: bool) -> bool:
    if NUMBER_ONLY.match(tok):
        return False
    low = tok.lower()
    if low in COMMON or low in MONTHS:
        return False
    if len(tok) == 1 and not tok.isupper():
        return False
    up = sum(ch.isupper() for ch in tok[1:])
    if tok[0].isupper():
        if first and tok[1:].islower() and low in COMMON:
            return False
        if first and tok.istitle() and len(tok) > 1 and up == 0:
            return True if low not in COMMON else False
        return True
    return up >= 1 or (any(ch.isdigit() for ch in tok) and any(ch.isalpha() for ch in tok) and "-" in tok)


def mentions(text: str) -> list[dict]:
    """Name-like candidates: {s, e, text}. Adjacent capitalised tokens separated by one space are merged (max 4)."""
    clean = CITE.sub(lambda m: " " * len(m.group(0)), text)
    toks = [(m.start(), m.end(), m.group(0)) for m in TOKEN.finditer(clean)]
    flags, out, i = [], [], 0
    for k, (s, e, t) in enumerate(toks):
        flags.append(is_namelike(t.strip(".-"), first=(k == 0)))
    while i < len(toks):
        if not flags[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(toks) and flags[j + 1] and j - i < 3 and clean[toks[j][1]:toks[j + 1][0]] == " " \
                and toks[j + 1][2][0].isupper() and toks[i][2][0].isupper():
            j += 1
        s, e = toks[i][0], toks[j][1]
        t = clean[s:e].strip(".,;:")
        if t:
            out.append({"s": s, "e": s + len(t), "text": t})
        i = j + 1
    return out


LEX_PATH = HERE / "results" / "lexicon.json"
_LEX = None


def lexicon():
    """Lower-case metric / dataset phrases seen in >= 3 TRAIN papers' tables (built by build_train.py; never from test)."""
    global _LEX
    if _LEX is None:
        _LEX = json.load(open(LEX_PATH, encoding="utf-8")) if LEX_PATH.exists() else []
    return _LEX


def lex_mentions(text: str, found: list[dict]) -> list[dict]:
    """add lexicon phrases (e.g. 'accuracy', 'success rate') that the capital-letter rule cannot see."""
    out = []
    low = CITE.sub(lambda m: " " * len(m.group(0)), text).lower()
    for ph in lexicon():
        for m in re.finditer(r"(?<![a-z0-9])" + re.escape(ph) + r"(?![a-z0-9])", low):
            if any(f["s"] < m.end() and f["e"] > m.start() for f in found + out):
                continue
            out.append({"s": m.start(), "e": m.end(), "text": text[m.start():m.end()], "lex": True})
    return out


def all_mentions(text: str) -> list[dict]:
    ms = mentions(text)
    return sorted(ms + lex_mentions(text, ms), key=lambda m: m["s"])


def norm(s: str) -> str:
    s = CITE.sub(" ", s or "")
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def shape(t: str) -> str:
    x = re.sub(r"[A-Z]", "A", t)
    x = re.sub(r"[a-z]", "a", x)
    x = re.sub(r"\d", "0", x)
    return re.sub(r"(.)\1{2,}", r"\1\1", x)[:12]


WORD = re.compile(r"[A-Za-z0-9@+\-]+")


def features(text: str, m: dict, para_count: dict | None = None) -> list[str]:
    """Sparse string features (hash/DictVectorizer ready) for one mention. Text-only: table evidence is added later."""
    t = m["text"]
    f = ["sh=" + shape(t), "len=%d" % min(len(t), 12), "w=" + t.lower()]
    if len(t.split()) > 1:
        f.append("multi")
    for k in range(len(t) - 2):
        f.append("c3=" + t[k:k + 3].lower())
    for tag, ok in (("allcaps", t.isupper()), ("digit", any(c.isdigit() for c in t)), ("hyph", "-" in t),
                    ("at", "@" in t), ("lowerupper", any(c.islower() for c in t) and any(c.isupper() for c in t[1:])),
                    ("pct", "%" in t), ("endsdigit", t[-1].isdigit())):
        if ok:
            f.append(tag)
    left = [w.lower() for w in WORD.findall(text[max(0, m["s"] - 60):m["s"]])][-4:]
    right = [w.lower() for w in WORD.findall(text[m["e"]:m["e"] + 60])][:4]
    for k, w in enumerate(reversed(left), 1):
        f.append(f"L{k}={w}")
        if k <= 2:
            f.append(f"Lb{k}={w}")
    for k, w in enumerate(right, 1):
        f.append(f"R{k}={w}")
    if left:
        f.append("L12=" + "_".join(left[-2:]))
    if right:
        f.append("R12=" + "_".join(right[:2]))
    before, after = text[:m["s"]].rstrip(), text[m["e"]:].lstrip()
    f.append("paren_before=%d" % before.endswith("("))
    f.append("num_after=%d" % bool(re.match(r"[\d(+\-]", after)))
    f.append("num_before=%d" % bool(re.search(r"[\d%]\s*(?:on|in|for|of)?\s*(?:the\s+)?$", before)))
    f.append("first=%d" % (m["s"] < 3))
    return f
