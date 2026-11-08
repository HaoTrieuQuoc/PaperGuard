"""Repair words broken by ligatures the PDF font could not map to text ("di erentiable", "tra c", "classi cation").

The glyphs ff, fi, fl, ffi, ffl sometimes have no Unicode mapping, so the extracted text has a gap where they were.
For each adjacent pair of word pieces we try every ligature and keep the join the BPE vocabulary of the
LayoutNet tokenizer finds most word-like (fewest tokens). Without a tokenizer the text is returned unchanged.
"""
from __future__ import annotations

import re
from functools import lru_cache

LIGATURES = ("ff", "fi", "fl", "ffi", "ffl")
_tok = None


def load_vocabulary(tokenizer_json: str | None):
    global _tok
    if not tokenizer_json:
        return
    try:
        from tokenizers import Tokenizer
        _tok = Tokenizer.from_file(tokenizer_json)
    except Exception:                                   # repair is best effort
        _tok = None


@lru_cache(maxsize=20000)
def _cost(word: str) -> int:
    return len(_tok.encode(" " + word, add_special_tokens=False).ids)


# word starts left behind when a leading "fl"/"fi" is lost: "tra c ow" -> "traffic flow"
HEADLESS = {"ow", "ows", "owing", "ight", "ights", "eld", "elds", "rst", "nding", "ndings", "nal", "nally", "lter", "lters"}


def _fix_inside(word: str) -> str:
    """'dierential' -> 'differential': the ligature vanished without leaving a gap."""
    if len(word) < 6 or not word.isalpha() or _cost(word) < 3:
        return word
    best = min(((_cost(word[:k] + lig + word[k:]), word[:k] + lig + word[k:])
                for k in range(1, len(word)) for lig in LIGATURES), default=(99, word))
    return best[1] if best[0] <= 2 and best[0] <= _cost(word) - 2 else word


def _split_glued(word: str) -> str:
    """'bayeswhich' -> 'bayes which': two words glued when a dash or space was lost in the PDF text."""
    if len(word) < 8 or not word.isalpha() or not word.islower() or _cost(word) < 3:
        return word
    best = min(((_cost(word[:k]) + _cost(word[k:]), word[:k] + " " + word[k:]) for k in range(3, len(word) - 2)),
               default=(99, word))
    return best[1] if best[0] < _cost(word) else word         # a tie is ambiguous ("bay eswhich"): keep the word


def split_glued(text: str | None) -> str | None:
    """Fallback query only: splitting also breaks real compounds ('backpropagation'), so never for display."""
    if not text or _tok is None:
        return text
    return " ".join(_split_glued(w) if w.isalpha() else w for w in text.split(" "))


def repair(text: str | None) -> str | None:
    if not text or _tok is None:
        return text
    words = text.split(" ")
    out, i = [], 0
    while i < len(words):
        a = words[i]
        if i + 1 < len(words):
            b = words[i + 1]
            ma, mb = re.fullmatch(r"([A-Za-z]{1,20})", a), re.fullmatch(r"([a-z]{1,20})([^\w]*)", b)
            if ma and mb:
                core_b, tail = mb.group(1), mb.group(2)
                if _cost(a) == 1 and len(a) > 3:              # 'a' is a whole word: the gap is the start of 'b'
                    if core_b in HEADLESS:
                        fixed = min(((_cost(lig + core_b), lig + core_b) for lig in LIGATURES))[1]
                        out.extend([a, fixed + tail])
                        i += 2
                        continue
                else:
                    sep = _cost(a) + _cost(core_b)
                    best = min(((_cost(a + lig + core_b), a + lig + core_b) for lig in LIGATURES))
                    if best[0] <= 2 and best[0] < sep:
                        out.append(best[1] + tail)
                        i += 2
                        continue
        m = re.fullmatch(r"([A-Za-z]+)([^\w]*)", a)
        out.append(_fix_inside(m.group(1)) + m.group(2) if m else a)
        i += 1
    for k in range(1, len(out)):                      # a headless word right after a word repaired above
        m = re.fullmatch(r"([a-z]+)([^\w]*)", out[k])
        if m and m.group(1) in HEADLESS and len(out[k - 1]) > 3:
            out[k] = min(((_cost(lig + m.group(1)), lig + m.group(1)) for lig in LIGATURES))[1] + m.group(2)
    return " ".join(out)
