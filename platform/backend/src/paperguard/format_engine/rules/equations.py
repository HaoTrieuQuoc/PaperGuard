"""Công thức: số công thức liên tục và tham chiếu tới công thức có thật."""
from ..core import Finding, Outcome, ev, rule
from ._numbering import check_sequence, unreadable_pages


@rule("F-EQ-01", "equations", "Công thức đánh số liên tục",
      "Công thức đánh số (1), (2), (3), … theo thứ tự xuất hiện, không trùng, không nhảy số.",
      "llncs.cls equation counter", "warning")
def eq_numbering(ctx):
    eqs = sorted(ctx.ir["equations"], key=lambda e: (e["order"], e["bbox"][1]))
    if not eqs:
        return Outcome(na="Không phát hiện công thức đánh số.")
    # an equation the text cites ("Eq. (4)") exists even if its number was not read from the page
    cited = {m["number"] for m in ctx.ir["mentions"] if m["kind"] == "equation"}
    out = check_sequence(eqs, "Công thức", evidence=lambda e: ev(e, f"({e['number']})"), known=cited,
                         fmt=lambda n: f"({n})", confidence=0.8, blind=unreadable_pages(ctx))
    return Outcome(out[:10], f"{len(eqs)} công thức đánh số: " + " ".join(f"({e['number']})" for e in eqs[:20]))


@rule("F-EQ-02", "equations", "Không nhắc tới công thức không tồn tại",
      "Mọi tham chiếu “Eq. (N)” / “Equation N” phải trỏ tới công thức có thật.", "Tính nhất quán tham chiếu chéo",
      "warning")
def eq_mentions(ctx):
    have = {e["number"] for e in ctx.ir["equations"]}
    mentions = [m for m in ctx.ir["mentions"] if m["kind"] == "equation"]
    if not mentions:
        return Outcome(na="Không có tham chiếu tới công thức.")
    if not have and ctx.blocks("equation"):
        return Outcome(na="Không đọc được số công thức để đối chiếu.")
    # no numbered equation and no displayed formula at all: every "Eq. (N)" points at nothing
    conf = 0.7 if have else 0.6
    bad, seen = [], set()
    for m in mentions:
        if m["number"] not in have and m["number"] not in seen:
            seen.add(m["number"])
            bad.append(m)
    if not bad:
        return Outcome(measured=f"{len(mentions)} tham chiếu hợp lệ")
    return Outcome([Finding(f"Văn bản nhắc tới “{m['text']}” nhưng không thấy công thức ({m['number']}).",
                            [ev(m, m["text"])], confidence=conf) for m in bad[:10]], f"{len(bad)} tham chiếu treo")
