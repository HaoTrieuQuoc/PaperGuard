"""Shared check for anything numbered 1, 2, 3, … in reading order: sections, figures, tables, equations.

Each number must be the previous one + 1. A finding names the neighbour it was compared with ("after Table 2 comes
Table 4: Table 3 is missing") instead of a count of what was detected, so a heading or caption the parser missed
does not shift every later number. Numbers known to exist from other evidence (a "3.1" sub-section implies a
section 3, a text mention of "Eq. (4)") fill a gap instead of being reported.
"""
from ..core import Finding, ev


def _span(a, b):
    return str(a) if a == b else f"{a}–{b}"


def check_sequence(items, name, *, number=lambda x: x["number"], evidence=ev, known=frozenset(), start=1,
                   fmt=str, confidence=1.0):
    """items: in reading order. name: "Hình", "Bảng", "Mục", … Returns findings (one per problem)."""
    out, prev, seen = [], None, {}
    for it in items:
        n = number(it)
        shown = fmt(n)
        if n in seen:
            first = seen[n]
            pages = f" (trang {first['page']} và {it['page']})" if first.get("page") != it.get("page") else ""
            out.append(Finding(f"{name} {shown} bị đánh số trùng{pages}.", [evidence(first), evidence(it)],
                               expected="mỗi số dùng một lần", actual=f"{shown} lặp lại", confidence=confidence))
            continue
        if prev is None:
            missing = [k for k in range(start, n) if k not in known]
            if missing:
                out.append(Finding(f"{name} đầu tiên mang số {shown}, đáng lẽ bắt đầu từ {fmt(start)}.", [evidence(it)],
                                   expected=fmt(start), actual=shown, confidence=confidence))
        elif n < prev:
            out.append(Finding(f"{name} {shown} đứng sau {name.lower()} {fmt(prev)}: số thứ tự phải tăng dần.",
                               [evidence(it)], expected=f"sau {fmt(prev)} là {fmt(prev + 1)}", actual=shown,
                               confidence=confidence))
            seen[n] = it
            continue
        elif n > prev + 1:
            missing = [k for k in range(prev + 1, n) if k not in known]
            if missing:
                gap = _span(fmt(missing[0]), fmt(missing[-1])) if len(missing) == n - prev - 1 else \
                    ", ".join(fmt(k) for k in missing)
                out.append(Finding(f"Sau {name.lower()} {fmt(prev)} là {name.lower()} {shown}: thiếu {name.lower()} {gap}.",
                                   [evidence(it)], expected=fmt(prev + 1), actual=shown, confidence=confidence))
        seen[n] = it
        prev = n if prev is None else max(prev, n)
    return out
