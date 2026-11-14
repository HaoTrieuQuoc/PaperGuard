"""Recompute derived numbers from the tables' own counts (rules C-ARITH-01, C-ARITH-02).

C-ARITH-01  ratio column vs its counts: a percentage column that equals count_a / count_b on most rows
            ("Accepted accuracy" = Correct / Accepted) is checked on every row.
C-ARITH-02  weighted aggregate: when another table gives per-row weights summing to 100% (traffic mix, class
            prior…) for the same row labels, the standardized aggregate is recomputed
                coverage  = Σ w·den/N
                ratio     = Σ w·num/N / Σ w·den/N      (conditioning on the accepted pool)
            and compared with every value the paper reports for that metric outside the per-row table.
            The message says when the reported value equals a tempting but different formula
            (Σ w·ratio_h, or the unweighted pooled ratio).
Numbers are compared on their rounding intervals; nothing is guessed when a table cannot be read.
"""
from __future__ import annotations

import re
from collections import defaultdict

from . import vocab as V
from .checker import _claim_out, location_label, scale_factor
from .numbers import Number, fmt, overlap
from .tables import Table

TOTAL_HDR = re.compile(r"incoming|total|queries|samples|instances|examples|^n$|count|size|all", re.I)


def _cols(t: Table):
    rows, cols = [], defaultdict(dict)
    for c in t.cells:
        if c.row_label not in rows:
            rows.append(c.row_label)
        cols[" / ".join(c.col_header) or f"col{c.col}"][c.row_label] = c
    return rows, cols


def _is_count(col: dict) -> bool:
    return all(c.value.decimals == 0 and not c.value.unit and c.value.value >= 0 and c.value.std is None
               for c in col.values())


def _pct(c) -> tuple[float, Number, float]:
    n = c.value
    f = 1.0 if n.unit == "%" or n.value > 1 else 100.0
    return n.value * f, n, f


def _ok(n: Number, f: float, v: float) -> bool:
    return overlap(n.interval(f), (v - 1e-9, v + 1e-9))


def _relations(rows, cols):
    """[(ratio header, num header, den header, ok rows, bad rows)]"""
    counts = [h for h, col in cols.items() if _is_count(col) and len(col) >= 2]
    out = []
    for ph, pcol in cols.items():
        if ph in counts or len(pcol) < 2:
            continue
        best = None
        for nh in counts:
            for dh in counts:
                if nh == dh:
                    continue
                ok, bad = [], []
                for r, pc in pcol.items():
                    a, b = cols[nh].get(r), cols[dh].get(r)
                    if not a or not b or b.value.value == 0:
                        continue
                    v, n, f = _pct(pc)
                    calc = 100 * a.value.value / b.value.value
                    (ok if _ok(n, f, calc) else bad).append((r, calc))
                if len(ok) >= 2 and len(ok) >= 0.6 * (len(ok) + len(bad)) and (best is None or len(ok) > len(best[3])):
                    best = (ph, nh, dh, ok, bad)
        if best:
            out.append(best)
    return out


def _weights(tables: list[Table], rows: list[str]):
    """A % column (in any table) over the same row labels that sums to 100%."""
    keys = {V.norm(r) for r in rows}
    for w in tables:
        wrows, wcols = _cols(w)
        for h, col in wcols.items():
            m = {V.norm(r): c for r, c in col.items()}
            if not keys <= set(m) or len(keys) < 2:
                continue
            vals = [_pct(m[k])[0] for k in keys]
            if abs(sum(vals) - 100) <= 0.6 and all(m[k].value.unit == "%" or m[k].value.value <= 1 for k in keys):
                return w, h, {k: _pct(m[k])[0] / 100 for k in keys}, m
    return None


def _metric_key(header: str, vocab) -> str | None:
    found = vocab.metric_mentions(header) or V.metric_mentions(header, header=True)
    return found[-1][2] if found else None


def check(tables: list[Table], claims: list[dict], vocab) -> tuple[list[dict], list[dict]]:
    findings, supported = [], []
    for t in tables:
        rows, cols = _cols(t)
        if len(rows) < 2:
            continue
        rels = _relations(rows, cols)
        for ph, nh, dh, ok, bad in rels:
            for r, calc in bad:                                   # C-ARITH-01
                cell = cols[ph][r]
                v, n, f = _pct(cell)
                findings.append(_finding(
                    "C-ARITH-01", "contradiction", "medium", 0.9,
                    f"{t.label} · {r} · {ph}: {cell.text} vs {fmt(calc, 1)}%",
                    f"Trong {t.label}, cột “{ph}” bằng {nh}/{dh} ở {len(ok)} hàng khác, nhưng hàng “{r}” ghi {cell.text} "
                    f"trong khi {cols[nh][r].text}/{cols[dh][r].text} = {fmt(calc, 2)}%.",
                    [_cell_claim(t, cell, ph, 1, True)],
                    _calc(t, [cols[nh][r], cols[dh][r]], calc, f"{nh} / {dh} = {cols[nh][r].text} / {cols[dh][r].text}"),
                    f"arith|row|{t.table_id}|{V.norm(r)}|{V.norm(ph)}"))
        wt = _weights(tables, rows)
        if not wt or not rels:
            continue
        wtab, wh, w, wcells = wt
        for ph, nh, dh, ok, bad in rels:
            others = [h for h, col in cols.items() if _is_count(col) and h not in (nh, dh)
                      and all(col[r].value.value >= cols[dh][r].value.value for r in rows if r in col and r in cols[dh])]
            if not others:
                continue
            Nh = next((h for h in others if TOTAL_HDR.search(h)), others[0])
            k = {V.norm(r): r for r in rows}
            cov = sum(w[x] * cols[dh][k[x]].value.value / cols[Nh][k[x]].value.value for x in w)
            hit = sum(w[x] * cols[nh][k[x]].value.value / cols[Nh][k[x]].value.value for x in w)
            agg = 100 * hit / cov
            naive = sum(w[x] * _pct(cols[ph][k[x]])[0] for x in w)
            pooled = 100 * sum(cols[nh][r].value.value for r in rows) / sum(cols[dh][r].value.value for r in rows)
            cov *= 100
            used = [t.table_id, wtab.table_id]
            src_cells = [cols[h][r] for h in (nh, dh, Nh) for r in rows] + list(wcells.values())
            mkey = _metric_key(ph, vocab)
            formula = (f"Σ w·{nh}/{Nh} ÷ Σ w·{dh}/{Nh} với w = “{wh}” ({wtab.label}) = {fmt(agg, 2)}%")
            targets = [("coverage", cov, f"Σ w·{dh}/{Nh} = {fmt(cov, 2)}%", "coverage"),
                       (mkey, agg, formula, ph)]
            for key, val, form, name in targets:
                if not key:
                    continue
                bad = []
                for c in claims:
                    if (c.get("metric") or {}).get("key") != key or (c.get("table") or {}).get("table_id") in used:
                        continue
                    if c.get("model") and V.norm(c["model"].get("text")) in {V.norm(r) for r in rows}:
                        continue
                    f, unit, notes = scale_factor(c)
                    c["_factor"], c["_unit"], c["_notes"] = f, unit, notes
                    if unit != "%":
                        continue
                    if _ok(c["_num"], f, val):
                        supported.append({"value": c["value_text"], "metric": name, "model": "tổng hợp có trọng số",
                                          "text": _out(c, 0, False), "cell": _calc(t, src_cells, val, form)})
                        continue
                    why = []
                    if key != "coverage" and _ok(c["_num"], f, naive):
                        why.append(f"giá trị ghi trùng với Σ w·{ph} = {fmt(naive, 2)}%, tức lấy trung bình độ chính xác "
                                   f"từng hàng theo trọng số đầu vào mà bỏ qua tỉ lệ được chấp nhận ({dh}/{Nh}) khác nhau")
                    elif key != "coverage" and _ok(c["_num"], f, pooled):
                        why.append(f"giá trị ghi trùng với tỉ lệ gộp không trọng số {fmt(pooled, 2)}%")
                    bad.append((c, why))
                if bad:
                    cs = [c for c, _ in bad]
                    why = next((w for _, w in bad if w), [])
                    sev = "high" if any(c.get("section_kind") in ("abstract", "introduction", "conclusion")
                                        for c in cs) else "medium"
                    shown = ", ".join(dict.fromkeys(c["value_text"] for c in cs))
                    findings.append(_finding(
                        "C-ARITH-02", "contradiction", sev, 0.9,
                        f"{name} tổng hợp: {shown} vs tính lại {fmt(val, 1)}%",
                        f"Bài ghi {name} tổng hợp = {shown} ({'; '.join(location_label(c) for c in cs)}), nhưng tính lại "
                        f"từ số đếm {t.label} và trọng số {wtab.label}: {form}." + (" Có thể " + why[0] + "." if why else ""),
                        [_out(c, 1, True) for c in cs], _calc(t, src_cells, val, form),
                        f"arith|agg|{t.table_id}|{key}"))
    return findings, supported


def _out(c: dict, cluster: int, outlier: bool) -> dict:
    c.setdefault("claim_id", f"a{id(c) % 100000}")
    return _claim_out(c, cluster, outlier)


def _cell_claim(t: Table, cell, header: str, cluster: int, outlier: bool) -> dict:
    return {"claim_id": f"{t.table_id}-r{cell.row}c{cell.col}", "value_text": cell.text, "display": cell.text,
            "cluster": cluster, "is_outlier": outlier, "page": t.page, "bbox_pdf": cell.bbox, "record_kind": "table",
            "section_kind": "table", "location_label": f"{t.label} (tr. {t.page}, hàng “{cell.row_label}”, cột “{header}”)",
            "caveats": [], "evidence": f"{t.label}: {cell.row_text}", "evidence_span": None, "confidence": 0.9,
            "highlights": [{"page": t.page, "bbox_pdf": cell.bbox, "role": "VALUE", "text": cell.text, "source": "direct"}]}


def _calc(t: Table, cells, val: float, form: str) -> dict:
    return {"claim_id": f"calc-{t.table_id}", "value_text": f"{fmt(val, 2)}%", "display": f"{fmt(val, 1)}% (tính lại)",
            "cluster": 0, "is_outlier": False, "page": t.page, "bbox_pdf": None, "record_kind": "computed",
            "section_kind": "table", "location_label": f"Tính lại từ số đếm trong {t.label}", "caveats": ["Giá trị tính lại"],
            "evidence": form, "evidence_span": None, "confidence": 1.0,
            "highlights": [{"page": t.page, "bbox_pdf": c.bbox, "role": "SOURCE", "text": c.text, "source": "direct"}
                           for c in cells]}


def _finding(rule, verdict, sev, conf, title, msg, reported, calc, fp):
    return {"finding_id": "", "module": "consistency", "rule_id": rule, "verdict": verdict, "severity": sev,
            "platform_severity": {"high": "error", "medium": "warning", "low": "info"}[sev], "confidence": conf,
            "tier": "A", "fingerprint": f"consistency|{fp}", "key": {}, "title": title, "message": msg,
            "values": [{"cluster": 0, "display": calc["display"], "n_claims": 1}] +
                      [{"cluster": 1, "display": r["display"], "n_claims": 1} for r in reported],
            "difference": {"label": "tính lại"}, "claims": [calc] + reported,
            "pairs": [], "reasons": ["Tính lại từ số đếm trong bảng (quy tắc số học, không phụ thuộc mô hình)"],
            "page": reported[0]["page"], "evidence_text": reported[0].get("evidence", "")[:300], "kind": "arith"}
