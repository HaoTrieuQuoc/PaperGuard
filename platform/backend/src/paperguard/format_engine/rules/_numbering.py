"""Shared check for anything numbered 1, 2, 3, … in reading order: sections, figures, tables, equations.

Each number must be the previous one + 1. A finding names the neighbour it was compared with ("after Table 2 comes
Table 4: Table 3 is missing") instead of a count of what was detected, so a heading or caption the parser missed
does not shift every later number. Numbers known to exist from other evidence (a "3.1" sub-section implies a
section 3, a text mention of "Eq. (4)") fill a gap instead of being reported.
"""
from ..core import Finding, ev


def unreadable_pages(ctx) -> frozenset:
    """Pages without a text layer (scans, pasted images): a number on them cannot be read, so a gap next to them
    is not evidence of a numbering error (F-PAGE-08 reports the page itself)."""
    return frozenset(pg["page"] for pg in ctx.ir["pages"] if pg["n_words"] < 5)


def _span(a, b):
    return str(a) if a == b else f"{a}–{b}"


def _lis_indices(unique, start):
    """Longest strictly increasing subsequence on (orig_idx, n, it), breaking ties by closeness to start + orig_idx."""
    m = len(unique)
    if m == 0:
        return set()
    # dp[i] = (length, -distance_penalty, prev_i)
    dp = []
    for i, (orig_i, n, _) in enumerate(unique):
        pen = abs(n - (start + orig_i))
        best = (1, -pen, -1)
        for j in range(i):
            if unique[j][1] < n:
                cand = (dp[j][0] + 1, dp[j][1] - pen, j)
                if cand[:2] > best[:2]:
                    best = cand
        dp.append(best)
    end = max(range(m), key=lambda i: dp[i][:2])
    out = set()
    while end != -1:
        out.add(end)
        end = dp[end][2]
    return out


def check_sequence(items, name, *, number=lambda x: x["number"], evidence=ev, known=frozenset(), start=1,
                   fmt=str, confidence=1.0, blind=frozenset()):
    """items: in reading order. name: "Hình", "Bảng", "Mục", … Returns findings (one per problem).
    blind: pages that could not be read (see unreadable_pages); a gap spanning one of them is not reported.
    Uses LIS so a single misnumbered outlier (e.g. [25], [2], [3], [4]) only flags [25] without cascading."""
    if not items:
        return []

    def hidden(a, b):                      # could the missing numbers sit on an unreadable page between a and b?
        return a is not None and b is not None and any(a <= pg <= b for pg in blind)

    # 1. Separate duplicates first so only first occurrences build the monotonic backbone.
    dup_findings = []
    seen = {}
    unique = []
    for orig_i, it in enumerate(items):
        n = number(it)
        shown = fmt(n)
        if n in seen:
            first = seen[n]
            pages = f" (trang {first['page']} và {it['page']})" if first.get("page") != it.get("page") else ""
            dup_findings.append((orig_i, Finding(
                f"{name} {shown} bị đánh số trùng{pages}.", [evidence(first), evidence(it)],
                expected="mỗi số dùng một lần", actual=f"{shown} lặp lại", confidence=confidence,
            )))
            continue
        seen[n] = it
        unique.append((orig_i, n, it))

    if not unique:
        return [f for _, f in dup_findings]

    # 2. Identify the main increasing backbone and bucket non-backbone outliers by interval.
    lis_idx = _lis_indices(unique, start)
    backbone = [unique[i] for i in range(len(unique)) if i in lis_idx]
    outliers_by_slot = {slot: [] for slot in range(-1, len(backbone))}
    slot = -1
    for i, entry in enumerate(unique):
        if i in lis_idx:
            slot += 1
        else:
            outliers_by_slot[slot].append(entry)

    # 3. Emit findings: one per outlier (covering its expected slot) and one per genuine gap.
    findings = list(dup_findings)

    first_orig, first_n, first_it = backbone[0]
    pre_outliers = outliers_by_slot[-1]
    pre_covered = set()
    for j, (orig_i, n, it) in enumerate(pre_outliers):
        exp = max(start, first_n - (len(pre_outliers) - j))
        msg = (f"{name} đầu tiên mang số {fmt(n)}, đáng lẽ là {fmt(exp)}." if orig_i == 0
               else f"{name} mang số {fmt(n)} không đúng thứ tự, đáng lẽ là {fmt(exp)}.")
        findings.append((orig_i, Finding(msg, [evidence(it)], expected=fmt(exp), actual=fmt(n), confidence=confidence)))
        pre_covered.add(exp)

    pre_missing = [k for k in range(start, first_n) if k not in known and k not in pre_covered]
    if pre_missing and not hidden(1, first_it.get("page")):
        if not pre_outliers:
            findings.append((first_orig, Finding(
                f"{name} đầu tiên mang số {fmt(first_n)}, đáng lẽ bắt đầu từ {fmt(start)}.",
                [evidence(first_it)], expected=fmt(start), actual=fmt(first_n), confidence=confidence,
            )))
        else:
            gap = _span(fmt(pre_missing[0]), fmt(pre_missing[-1])) if len(pre_missing) == pre_missing[-1] - pre_missing[0] + 1 else \
                ", ".join(fmt(k) for k in pre_missing)
            findings.append((first_orig, Finding(
                f"Trước {name.lower()} {fmt(first_n)}: thiếu {name.lower()} {gap}.",
                [evidence(first_it)], expected=fmt(pre_missing[0]), actual=fmt(first_n), confidence=confidence,
            )))

    for k in range(len(backbone) - 1):
        _, prev_n, prev_it = backbone[k]
        cur_orig, cur_n, cur_it = backbone[k + 1]
        mid_covered = set()
        open_slots = [m for m in range(prev_n + 1, cur_n) if m not in known]
        for j, (orig_i, n, it) in enumerate(outliers_by_slot[k]):
            if j < len(open_slots):
                exp = open_slots[j]
                msg = f"{name} {fmt(n)} không đúng thứ tự (sau {name.lower()} {fmt(prev_n)} đáng lẽ là {fmt(exp)})."
                mid_covered.add(exp)
                exp_str = fmt(exp)
            else:
                msg = f"{name} {fmt(n)} không đúng thứ tự (nằm giữa {name.lower()} {fmt(prev_n)} và {fmt(cur_n)})."
                exp_str = f"giữa {fmt(prev_n)} và {fmt(cur_n)}"
            findings.append((orig_i, Finding(msg, [evidence(it)], expected=exp_str, actual=fmt(n), confidence=confidence)))
        missing = [m for m in open_slots if m not in mid_covered]
        if missing and not hidden(prev_it.get("page"), cur_it.get("page")):
            gap = _span(fmt(missing[0]), fmt(missing[-1])) if len(missing) == cur_n - prev_n - 1 else \
                ", ".join(fmt(m) for m in missing)
            findings.append((cur_orig, Finding(
                f"Sau {name.lower()} {fmt(prev_n)} là {name.lower()} {fmt(cur_n)}: thiếu {name.lower()} {gap}.",
                [evidence(cur_it)], expected=fmt(prev_n + 1), actual=fmt(cur_n), confidence=confidence,
            )))

    _, last_n, _ = backbone[-1]
    for j, (orig_i, n, it) in enumerate(outliers_by_slot[len(backbone) - 1]):
        exp = last_n + 1 + j
        findings.append((orig_i, Finding(
            f"{name} {fmt(n)} đứng sau {name.lower()} {fmt(last_n)}: số thứ tự phải tăng dần.",
            [evidence(it)], expected=f"sau {fmt(last_n)} là {fmt(exp)}", actual=fmt(n), confidence=confidence,
        )))

    findings.sort(key=lambda t: t[0])
    return [f for _, f in findings]
