"""Reading numbers the way a reader does: value, unit, how precisely it was written, ± std, bounds.

Every comparison in the module uses the *rounding interval* of a number: "92.3" stands for any value in
[92.25, 92.35], "92%" for [91.5, 92.5]. Two numbers agree when their intervals overlap (statcheck-style),
so "0.887" and "88.7%" agree but "92" and "92.9" do not.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

MINUS = "−–‐‑"            # − – ‐ ‑ used as minus signs in PDFs
NUM_CORE = r"(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)"
NUMBER_RE = re.compile(
    rf"(?P<sign>[-+{MINUS}])?(?P<num>{NUM_CORE})"
    rf"(?:\s?(?P<exp>[eE][-+{MINUS}]?\d+))?"
    r"(?:\s?(?P<scale>[kKMB])(?![A-Za-z]))?"
    r"(?:\s?(?P<unit>%|‰|pp\b|x\b|×(?!\s*\d)))?"
    rf"(?:\s?(?:±|\+/-|\+-)\s?(?P<std>{NUM_CORE})\s?%?)?"
)
SCALE = {"k": 1e3, "K": 1e3, "M": 1e6, "B": 1e9}


@dataclass
class Number:
    text: str
    value: float                     # as written (after K/M/B, before % conversion)
    decimals: int                    # digits after the point as written (resolution = 10^-decimals)
    unit: str = ""                   # "%", "x", "" …
    std: float | None = None
    sign: str = ""
    exp: int = 0                     # 3e-4 -> exp=-4 (resolution follows the exponent)
    scale: float = 1.0
    bound: str | None = None         # ">=" | "<=" | "~" (about) | None
    notes: list = field(default_factory=list)

    @property
    def resolution(self) -> float:
        return 10.0 ** (-self.decimals) * (10.0 ** self.exp) * self.scale

    def interval(self, factor: float = 1.0) -> tuple[float, float]:
        """Rounding interval on the given scale (factor 100 = fraction converted to percent)."""
        half = self.resolution / 2 * factor
        v = self.value * factor
        if self.bound == "~":                            # "about 90%": wide on purpose, never decisive
            half = max(half, abs(v) * 0.02, self.resolution * factor)
        return v - half - 1e-12, v + half + 1e-12

    def display(self) -> str:
        return self.text.strip()


def parse_number(text: str) -> Number | None:
    """Parse one number token ('92.3%', '0.887', '1,024', '50K', '3e-4', '85.1±0.3', '2.23x')."""
    t = text.strip().strip("()[]{}").rstrip(",;:").replace(" ", " ").replace(" ", " ")
    t = t.replace("·", ".")                               # "0·92" in some fonts
    m = NUMBER_RE.fullmatch(t) or NUMBER_RE.match(t)
    if not m:
        return None
    return _from_match(m)


def _from_match(m: re.Match) -> Number | None:
    raw = m.group("num")
    try:
        v = float(raw.replace(",", ""))
    except ValueError:
        return None
    decimals = len(raw.split(".")[1]) if "." in raw else 0
    exp = 0
    if m.group("exp"):
        exp = int(m.group("exp")[1:].replace("−", "-").replace("–", "-"))
        v *= 10.0 ** exp
    scale = 1.0
    if m.group("scale"):
        scale = SCALE[m.group("scale")]
        v *= scale
    sign = m.group("sign") or ""
    if sign and sign != "+":
        v = -v
    unit = (m.group("unit") or "").strip()
    unit = "x" if unit in ("×",) else unit
    std = None
    if m.group("std"):
        try:
            std = float(m.group("std").replace(",", ""))
        except ValueError:
            std = None
    return Number(text=m.group(0), value=v, decimals=decimals, unit=unit, std=std, sign=sign, exp=exp, scale=scale)


def find_numbers(text: str):
    """All number mentions in a sentence: (start, end, Number). Identifier digits (ResNet50, val2017, v5) are skipped."""
    out = []
    masked = set()
    for m in _NOT_A_VALUE.finditer(text):                # 2.18.1, 1/4, 227 × 227, 10.1007/…
        masked.update(range(*m.span()))
    for m in NUMBER_RE.finditer(text):
        s, e = m.span()
        if s in masked:
            continue
        # sign glued to a word is a hyphen ("SPD-n", "w/o-3"), not a minus
        prev = text[s - 1] if s > 0 else " "
        if m.group("sign") and (prev.isalnum() or prev in ")]"):
            continue
        if prev.isalnum() or prev in "_@#/^.":           # ResNet50, val2017, mAP@0.5, x^2
            continue
        if e < len(text) and (text[e].isalpha() and not m.group("unit") and not m.group("scale")):
            continue                                     # 3D, 2nd, 10th, 5G
        if e < len(text) and text[e] in "-–" and e + 1 < len(text) and text[e + 1].isalpha():
            continue                                     # 3-layer, 5-fold
        if e < len(text) and text[e] == "/" and e + 1 < len(text) and text[e + 1].isdigit():
            continue
        n = _from_match(m)
        if n is not None:
            out.append((s, e, n))
    return out


_NOT_A_VALUE = re.compile(r"\d+(?:\.\d+){2,}|\d+\s?/\s?\d+|\d+\s?[×x]\s?\d+(?:\s?[×x]\s?\d+)*|\b10\.\d{4,}/\S+")


def is_year(n: Number) -> bool:
    return n.decimals == 0 and not n.unit and n.std is None and n.scale == 1 and 1900 <= abs(n.value) <= 2099


def overlap(a: tuple[float, float], b: tuple[float, float]) -> bool:
    return a[0] <= b[1] and b[0] <= a[1]


def satisfies_bound(bound_num: Number, other: Number, fa: float, fb: float) -> bool:
    lo, hi = other.interval(fb)
    v = bound_num.value * fa
    if bound_num.bound == ">=":
        return hi >= v
    if bound_num.bound == "<=":
        return lo <= v
    return overlap(bound_num.interval(fa), (lo, hi))


def digits(n: Number) -> str:
    return re.sub(r"\D", "", f"{abs(n.value / max(n.scale, 1)):.{n.decimals}f}")


def near_miss(a: Number, b: Number, fa: float, fb: float) -> str | None:
    """Why two non-matching numbers look like the same number written wrongly (typo, swapped digits), or None."""
    va, vb = a.value * fa, b.value * fb
    if va == vb:
        return None
    res = min(a.resolution * fa, b.resolution * fb)
    diff = abs(va - vb)
    if res > 0 and diff <= 3 * res + 1e-12:
        return f"lệch {round(diff / res)} đơn vị ở chữ số cuối"
    da, db = digits(a), digits(b)
    if len(da) == len(db) >= 2 and a.decimals == b.decimals and fa == fb:
        diff_at = [i for i in range(len(da)) if da[i] != db[i]]
        if len(diff_at) == 2 and diff_at[1] == diff_at[0] + 1 and da[diff_at[0]] == db[diff_at[1]] \
                and da[diff_at[1]] == db[diff_at[0]]:
            return "đảo hai chữ số cạnh nhau"
    return None


def one_digit_off(a: Number, b: Number) -> bool:
    """Same length and decimals, exactly one digit different (92.31 / 92.81), not the leading digit: the other common
    typo besides a small last-digit change and swapped digits."""
    da, db = re.sub(r"\D", "", a.text), re.sub(r"\D", "", b.text)
    diff = [i for i, (x, y) in enumerate(zip(da, db)) if x != y]
    return a.decimals == b.decimals and len(da) == len(db) >= 3 and len(diff) == 1 and diff[0] > 0


def typo_reason(a: Number, b: Number, fa: float = 1, fb: float = 1) -> str | None:
    """near_miss, plus one digit off (on the same scale). In the TTG study (research/ttg/runs/rerank_ctx) adding the
    one-digit case raised injected misprints caught on the right cell from 0.47 to 0.53 on excluded_v2."""
    why = near_miss(a, b, fa, fb)
    if why or fa != fb or a.value * fa == b.value * fb:
        return why
    return "sai một chữ số" if one_digit_off(a, b) else None


def fmt(v: float, decimals: int) -> str:
    if decimals <= 0:
        return f"{v:.0f}"
    return f"{v:.{min(decimals, 6)}f}"


def magnitude_label(diff: float, unit: str) -> str:
    if unit == "%":
        return f"{diff:.2f}".rstrip("0").rstrip(".") + " điểm %"
    if diff == 0 or not math.isfinite(diff):
        return "0"
    return f"{diff:.4g}"
