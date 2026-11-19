"""Model 3: controlled comparison of numeric claims (consistency.json, schema pg-model3-consistency-1.0).

Claims come from the rule-based extractor or from FactTagger's fact.json; the logic is the same:

1. Normalise: metric scale (fraction <-> %), rounding interval of each number, model/dataset/split keys.
2. A sentence claim is first looked up in the tables (value-anchored): same metric, same model, compatible
   dataset/split. If one of those cells holds the same number (within rounding) the claim is *supported*.
   If none does, the claim is compared with the cell it must be about (unique cell) or with the cell that looks like
   the same number written wrongly (typo, swapped digits). Otherwise it stays unchecked instead of guessed.
3. Sentence claims with the same key (model, metric, dataset, split) are compared with each other.
4. Settings (epochs, learning rate, batch size…) written twice with different values are flagged for review.
5. Values of one key are clustered (union-find on agreeing pairs); a key with >= 2 clusters is one finding.

Tier A (verdict "contradiction") only when both sides are explicit and confident; everything else that disagrees is
"needs_review". The checker never says "wrong": a lecturer decides (verdicts go to Memory by fingerprint).
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from . import vocab as V
from .document import SECTION_VI, SUMMARY_KINDS
from .numbers import Number, fmt, magnitude_label, overlap, satisfies_bound, typo_reason

SCHEMA = "pg-model3-consistency-1.0"
PRODUCER = "paperguard.consistency 1.0.0"
TIER_A_MIN_CONF = 0.6
PAGE_PRIOR = True        # several tables hold the sentence's key: keep the table printed on (or next to) its page
SEVERITY_TO_PLATFORM = {"high": "error", "medium": "warning", "low": "info"}


# ---------------------------------------------------------------------------------------------- normalisation
def scale_factor(c: dict) -> tuple[float, str, list[str]]:
    """Factor that puts the claim on its comparison scale, the unit of that scale, and notes."""
    n: Number = c["_num"]
    key = c["metric"]["key"]
    if key in V.RATIO_METRICS:
        if n.unit == "%":
            return 1.0, "%", []
        if abs(n.value) <= 1.0 and not c.get("percent_context") and n.decimals >= 1:
            return 100.0, "%", ["Đã quy đổi tỉ lệ → %"]
        if abs(n.value) <= 1.0 and n.decimals == 0 and n.value in (0, 1) and not c.get("percent_context"):
            return 100.0, "%", ["Đã quy đổi tỉ lệ → %"]
        return 1.0, "%", []
    if n.unit == "%":
        return 1.0, "%", []
    return 1.0, n.unit or "", []


def agree(a: dict, b: dict) -> bool:
    na, nb = a["_num"], b["_num"]
    if a["_unit"] != b["_unit"] and not (a["_unit"] in ("", "%") and b["_unit"] in ("", "%")):
        return False
    fa, fb = a["_factor"], b["_factor"]
    if na.bound in (">=", "<="):
        return satisfies_bound(na, nb, fa, fb)
    if nb.bound in (">=", "<="):
        return satisfies_bound(nb, na, fb, fa)
    return overlap(na.interval(fa), nb.interval(fb))


def comparable(a: dict, b: dict) -> bool:
    """Same unit family; a fraction-only custom metric is not compared with a percentage of it."""
    if a["_unit"] == b["_unit"]:
        return True
    return {a["_unit"], b["_unit"]} <= {"", "%"} and a["metric"]["key"] in V.RATIO_METRICS


def value_on_scale(c: dict) -> float:
    return c["_num"].value * c["_factor"]


def display(c: dict) -> str:
    n: Number = c["_num"]
    v = n.value * c["_factor"]
    dec = max(0, n.decimals - (2 if c["_factor"] == 100 else 0))
    s = fmt(v, dec) + ("%" if c["_unit"] == "%" else (n.unit if n.unit and n.unit != "%" else ""))
    if n.std is not None:
        s += f" ± {n.std:g}"
    if n.bound == ">=":
        s = "≥ " + s
    elif n.bound == "<=":
        s = "≤ " + s
    elif n.bound == "~":
        s = "≈ " + s
    return s


# ---------------------------------------------------------------------------------------------- matching
def _model_match(text_claim: dict, cell: dict, vocab) -> bool:
    tm, cm = text_claim["model"], cell["model"]
    if tm["key"] == "__ours__":
        return bool(cm.get("ours"))
    if tm["key"] == cm["key"]:
        return True
    named = tm.get("named") or tm["key"]
    return bool(named) and cm["key"].startswith(named) and named not in vocab.models_exact


def _split_ok(a: dict, b: dict) -> bool:
    sa, sb = (a.get("split") or {}).get("key"), (b.get("split") or {}).get("key")
    return not (sa and sb and sa != sb)


def _explicit(c: dict) -> bool:
    return c["model"].get("how") not in ("previous_sentence",) and c["_num"].bound != "~"


def location_label(c: dict) -> str:
    if c["record_kind"] == "table":
        t = c["table"]
        bits = [f"tr. {c['page']}"]
        if t.get("row") is not None and t.get("col") is not None:
            bits.append(f"R{t['row']}·C{t['col']}")
        if t.get("row_label"):
            bits.append(f"hàng “{t['row_label'][:60]}”")
        col = t.get("col_header") or ""
        if t.get("group"):
            col = f"{t['group']} / {col}" if col else t["group"]
        if col:
            bits.append(f"cột “{col[:60]}”")
        return f"{t['table_label']} ({', '.join(bits)})"
    kind = c.get("section_kind") or "other"
    title = c.get("section_title") or SECTION_VI.get(kind, "")
    if kind == "abstract":
        title = "Abstract"
    return f"{title or SECTION_VI.get(kind, 'Thân bài')} (tr. {c['page']})"


def _caveats(c: dict) -> list[str]:
    out = list(c.get("caveats") or [])
    out += c.get("_notes", [])
    if c.get("dataset_inferred"):
        out.append("Dataset suy ra từ bảng")
    if c.get("split_inferred"):
        out.append("Split suy ra từ bảng")
    if c["_num"].std is not None:
        out.append("Có ± độ lệch chuẩn")
    if c["_num"].bound == "~":
        out.append("Số xấp xỉ (about/≈)")
    elif c["_num"].bound:
        out.append("Là cận (over/at least…)")
    if (c.get("markers") or {}).get("aggregate"):
        out.append(f"Giá trị tổng hợp ({c['markers']['aggregate']})")
    return list(dict.fromkeys(out))


def _nearest_table(t: dict, cand: list[dict]) -> list[dict]:
    """Cells of the one table printed closest to the sentence (same or next page), when the candidates span several
    tables and that table is strictly the closest. In the TTG study (research/ttg/runs/rerank_ctx) the page distance
    raised the right-table rate of the learned ranker from 0.62 to 0.82; papers print a table where they discuss it."""
    page = t.get("page")
    pages = {}
    for c in cand:
        pages.setdefault((c.get("table") or {}).get("table_id"), c.get("page"))
    if not PAGE_PRIOR or page is None or len(pages) < 2 or None in pages.values():
        return cand
    dist = sorted((abs(p - page), tid) for tid, p in pages.items())
    if dist[0][0] > 1 or dist[1][0] == dist[0][0]:
        return cand
    return [c for c in cand if (c.get("table") or {}).get("table_id") == dist[0][1]]


def _pair_tier(a: dict, b: dict, how: str, n_cells: int = 1) -> tuple[str, list[str]]:
    reasons = []
    tier = "A"
    for c in (a, b):
        if c.get("needs_review"):
            tier, _ = "B", reasons.append("Một giá trị được FactTagger đánh dấu cần xem lại")
        if c.get("conf", 0) < TIER_A_MIN_CONF:
            tier = "B"
            reasons.append(f"Độ tin cậy trích xuất thấp ({c.get('conf', 0):.2f})")
        if not _explicit(c):
            tier = "B"
            reasons.append("Thiếu thông tin tường minh (mô hình lấy từ câu trước hoặc số xấp xỉ)")
        if c.get("split_assumed"):
            tier = "B"
            reasons.append("Split giả định là test")
        if c.get("dataset_inferred") and c.get("_many_datasets"):
            tier = "B"
            reasons.append("Dataset không ghi trong câu, bài có nhiều dataset")
    if (a["_num"].std is None) != (b["_num"].std is None):
        tier = "B"
        reasons.append("Một bên là mean ± std, bên kia là giá trị đơn")
    ma, mb = (a.get("markers") or {}).get("aggregate"), (b.get("markers") or {}).get("aggregate")
    if ma != mb and (ma or mb):
        tier = "B"
        reasons.append("Khác loại tổng hợp (average/best…)")
    if how != "unique":
        tier = "B"
    if n_cells > 1 and how == "unique":
        tier = "B"
    return tier, list(dict.fromkeys(reasons))


# ---------------------------------------------------------------------------------------------- context guard
_FROM_TO = re.compile(r"\bfrom\s+[~≈]?\d[\d.,]*\s*%?\s+to\s*$", re.I)
_VARIANT = re.compile(r"\b(with|w/o?|using|after|plus|trained\s+with|fine-?tuned)\b|\s\+\s?", re.I)
_LABEL = re.compile(r"([A-Za-z][\w\-]*(?:[ -][\w\-]+){0,2})\s*:\s*$")


def _context_guard(t: dict, vocab) -> str | None:
    """Why this sentence value must not be compared with the base table row, or None.

    The rule extractor binds a value to the model and dataset named in the sentence; three wordings break that:
    "from 60.0% to 65.4%" (the second value is after a change), "ResNet-50 with CutOut: 41.3%" (a variant of the
    row), and "IN-C: 32.2%, IN-Patch: 53.0%" read with the wrong dataset. Exact matches stay supported.
    """
    ev, span = t.get("evidence") or "", t.get("evidence_span")
    if not ev or not span:
        return None
    before = ev[:span[0]]
    if _FROM_TO.search(before):
        return "giá trị sau “from … to” (điều kiện khác)"
    mt = (t.get("model") or {}).get("text") or ""
    i = before.lower().rfind(mt.lower()) if mt else -1
    if i >= 0 and _VARIANT.search(before[i + len(mt):]):
        return "mô hình có biến thể/điều kiện (with, using, +…)"
    m = _LABEL.search(before[-40:])
    ds = (t.get("dataset") or {}).get("text") or ""
    if m and ds:
        named = [k for _, _, k, _ in vocab.dataset_mentions(m.group(1))]
        if named and (t.get("dataset") or {}).get("key") not in named:
            return "số ghi ngay sau tên dataset khác"
    return None


# ---------------------------------------------------------------------------------------------- list alignment
def _align_lists(text: list[dict], by_metric: dict, vocab) -> int:
    """Sentences that list N values for one model and metric "on the N datasets / respectively".

    The rule extractor cannot tell which dataset each value belongs to (dataset_multi), so a wrong value used to fall
    into "unresolved". Here the values are aligned, in reading order, with a table row of that model whose cells for
    the metric are exactly N, left to right. The row must agree on at least N-1 values (and at least 2): then the row
    is the one the sentence describes, and each value is pinned to its cell (`_pinned`). Returns the number pinned.
    """
    groups = defaultdict(list)
    for t in text:
        if t.get("dataset") or not t.get("dataset_multi") or not t.get("model") or not t.get("metric"):
            continue
        if t["_num"].bound or (t.get("markers") or {}).get("aggregate"):
            continue
        groups[(t.get("block"), t.get("evidence"), t["model"]["key"], t["metric"]["key"])].append(t)
    n_pinned = 0
    for (_, _, _, mkey), ts in groups.items():
        n = len(ts)
        if n < 2:
            continue
        ts.sort(key=lambda c: (c.get("evidence_span") or [0])[0])
        ref = ts[0].get("table_ref")
        rows = defaultdict(list)
        for c in by_metric.get(mkey, []):
            tb = c.get("table") or {}
            if ref and tb.get("table_id") != ref:
                continue
            if not (_model_match(ts[0], c, vocab) and _split_ok(ts[0], c) and comparable(ts[0], c)):
                continue
            label = "".join(str(tb.get("row_label") or "").lower().split())
            rows[(tb.get("table_id"), label)].append(c)   # one row label; datasets may be columns or row groups
        rows = {k: sorted(cs, key=lambda c: ((c.get("table") or {}).get("row", 0), (c.get("bbox") or [0])[0]))
                for k, cs in rows.items() if len({(c.get("dataset") or {}).get("key") for c in cs}) == len(cs) >= 2}
        # a sentence may list several metrics one after the other ("... 0.64, 0.82, 0.77, and MRFRs of 0.14, ...")
        # while the extractor gave them one metric: align each run of k values with rows of k cells.
        for k in sorted({len(cs) for cs in rows.values()}, reverse=True):
            if n % k:
                continue
            for i0 in range(0, n, k):
                chunk = ts[i0:i0 + k]
                if any("_pinned" in t for t in chunk):
                    continue
                best, best_hits, best_score = None, -1, -1
                for cs in rows.values():
                    if len(cs) != k:
                        continue
                    hits = sum(1 for t, c in zip(chunk, cs) if agree(t, c))
                    near = sum(1 for t, c in zip(chunk, cs) if not agree(t, c)
                               and typo_reason(t["_num"], c["_num"], t["_factor"], c["_factor"]))
                    if (hits + near, hits) > (best_score, best_hits):
                        best, best_hits, best_score = cs, hits, hits + near
                # the row is the sentence's row when the other values agree exactly, or a typo away
                if best is None or best_hits < 1 or best_score < max(2, k - 1):
                    continue
                row = (best[0].get("table") or {}).get("row_label") or best[0]["model"]["text"]
                for t, c in zip(chunk, best):
                    t["_pinned"] = c
                    t["dataset"] = dict(c.get("dataset") or {}, how="list_order")
                    t["_pin_reason"] = (f"Câu liệt kê {k} giá trị cho “{t['model']['text']}” / {t['metric']['text']} "
                                        f"theo thứ tự các dataset; {best_hits}/{k} giá trị khớp đúng hàng “{row}”")
                    n_pinned += 1
    return n_pinned


# ---------------------------------------------------------------------------------------------- main
def check(claims: list[dict], settings: list[dict], vocab, meta: dict) -> dict:
    """claims: result claims (text + table), settings: setting claims (text). Returns the consistency report."""
    for c in claims + settings:
        f, unit, notes = scale_factor(c)
        c["_factor"], c["_unit"], c["_notes"] = f, unit, notes
    vocab.models_exact = set()
    text = [c for c in claims if c["record_kind"] == "text"]
    cells = [c for c in claims if c["record_kind"] == "table" and not c.get("_anchor_only")]
    all_datasets = {c["dataset"]["key"] for c in claims if c.get("dataset")}
    many_ds = len(all_datasets) > 1
    for c in claims:
        c["_many_datasets"] = many_ds
    per_sent = Counter((c.get("evidence"), c["metric"]["key"]) for c in text if c.get("metric"))
    for c in text:
        if c.get("metric") and per_sent[(c.get("evidence"), c["metric"]["key"])] > 1:
            c["_list"] = True
    for k, c in enumerate(claims + settings):
        c["claim_id"] = f"c{k + 1}"
    exact_models = {c["model"]["key"] for c in cells}
    vocab.models_exact = exact_models

    by_metric = defaultdict(list)
    for c in cells:
        by_metric[c["metric"]["key"]].append(c)

    pairs = []                      # (a, b, tier, reasons, kind)
    supported = []                  # (text claim, cell)
    unresolved = Counter()
    key_of = {}                     # claim_id -> block key
    n_aligned = _align_lists(text, by_metric, vocab)
    for t in text:
        if t.get("model") and t.get("metric") and "_pinned" not in t:
            why = _context_guard(t, vocab)
            if why:
                t["_variant"] = why        # still counted as supported if it equals a cell; never paired otherwise
    for t in text:
        if not t.get("model") or not t.get("metric"):
            continue
        c = t.get("_pinned")
        if c is not None:
            key_of[t["claim_id"]] = _cell_key(c)
            if agree(t, c) or t.get("_verdict") == "match":   # anchor.num_agree already matched it (x100 etc.)
                supported.append((t, c))
            else:
                tier, reasons = _pair_tier(t, c, "unique", 1)
                if t.get("_force_b"):
                    tier = "B"
                reasons.insert(0, t["_pin_reason"])
                pairs.append((t, c, tier, reasons, "text_table"))
            continue
        cand = [c for c in by_metric.get(t["metric"]["key"], []) if _model_match(t, c, vocab) and _split_ok(t, c)
                and comparable(t, c)]
        if not cand:
            continue
        ref = t.get("table_ref")
        if ref and any((c.get("table") or {}).get("table_id") == ref for c in cand):
            cand = [c for c in cand if c["table"]["table_id"] == ref]   # the paragraph discusses this table
        elif not ref:
            cand = _nearest_table(t, cand) if not any(agree(t, c) for c in cand) else cand
        tds = (t.get("dataset") or {}).get("key")
        if tds:
            same_ds = [c for c in cand if (c.get("dataset") or {}).get("key") == tds]
            no_ds = [c for c in cand if not c.get("dataset")]
            cand_ds = same_ds or (no_ds if not many_ds else [])
        else:
            cand_ds = cand
        if not cand_ds:
            unresolved["không có ô cùng dataset"] += 1
            continue
        hits = [c for c in cand_ds if agree(t, c)]
        if hits:
            supported.append((t, hits[0]))
            key_of[t["claim_id"]] = _cell_key(hits[0])
            continue
        if t.get("_variant"):
            unresolved[t["_variant"]] += 1
            continue
        if t["_num"].bound in (">=", "<="):
            unresolved["cận không thỏa (bỏ qua)"] += 1
            continue
        keys = {_cell_key(c) for c in cand_ds}
        if t["_num"].bound or (t.get("markers") or {}).get("aggregate"):
            unresolved["cận/giá trị tổng hợp, không so trực tiếp"] += 1
            continue
        n_cols = len({((c.get("table") or {}).get("table_id"), (c.get("table") or {}).get("col_header")) for c in cand_ds})
        if n_cols > 1 and len(keys) == 1:                 # Cora 2C / 6C / 12C: one key, several budget columns
            unresolved["có nhiều cột (khác thiết lập), câu không nêu cột"] += 1
            continue
        if tds and len(keys) == 1:
            # the sentence names model, metric and dataset and there is exactly one such cell: it must be that cell
            c = cand_ds[0]
            tier, reasons = _pair_tier(t, c, "unique", len(cand_ds))
            reasons.insert(0, "Câu nêu rõ mô hình, metric, dataset; bảng chỉ có một ô tương ứng")
            pairs.append((t, c, tier, reasons, "text_table"))
            key_of[t["claim_id"]] = _cell_key(c)
            continue
        if not tds and len(keys) == 1 and not many_ds:
            c = cand_ds[0]
            t["dataset_inferred"] = True
            tier, reasons = _pair_tier(t, c, "unique", len(cand_ds))
            reasons.insert(0, "Bài chỉ có một dataset; bảng chỉ có một ô tương ứng")
            pairs.append((t, c, tier, reasons, "text_table"))
            key_of[t["claim_id"]] = _cell_key(c)
            continue
        near = [(c, typo_reason(t["_num"], c["_num"], t["_factor"], c["_factor"])) for c in cand_ds]
        near = [(c, why) for c, why in near if why]
        if len(near) == 1 and n_cols == 1:
            c, why = near[0]
            tier, reasons = _pair_tier(t, c, "near", len(cand_ds))
            reasons.insert(0, f"Không khớp ô nào trong {len(cand_ds)} ô của “{t['model']['text']}” / "
                              f"{t['metric']['text']}; gần nhất là ô này ({why})")
            pairs.append((t, c, "B", reasons, "text_table_near"))
            key_of[t["claim_id"]] = _cell_key(c)
            continue
        if tds:
            unresolved["có nhiều ô (khác thiết lập), không khớp ô nào"] += 1
            t["_unmatched_cells"] = len(cand_ds)
        else:
            unresolved["câu không nêu dataset, có nhiều ô"] += 1

    # sentence vs sentence: same explicit key
    groups = defaultdict(list)
    for t in text:
        if not t.get("model") or not t.get("metric") or t.get("_variant") or t.get("source") in ("anchor", "linker", "ttg"):
            continue                        # anchor claims are compared with their cell only
        ds = (t.get("dataset") or {}).get("key") or ("" if not many_ds else None)
        if ds is None or t.get("dataset_multi"):
            continue
        if t.get("_list") or t["_num"].bound or (t["metric"]["key"] not in V.METRICS and t["_unit"] != "%"):
            continue                                      # lists / bounds / paper-specific names: too ambiguous
        k = ("text", t["model"]["key"], t["metric"]["key"], ds, (t.get("split") or {}).get("key") or "",
             t.get("table_ref") or "")
        groups[k].append(t)
    for k, ts in groups.items():
        if len(ts) < 2:
            continue
        for i in range(len(ts)):
            for j in range(i + 1, len(ts)):
                a, b = ts[i], ts[j]
                if a["evidence"] == b["evidence"] or not comparable(a, b):
                    continue                              # two numbers of one sentence are two things
                if agree(a, b):
                    pairs.append((a, b, "A", [], "text_text_ok"))
                else:
                    tier, reasons = _pair_tier(a, b, "unique")
                    reasons.insert(0, "Hai câu nêu cùng mô hình, metric, dataset với giá trị khác nhau")
                    pairs.append((a, b, tier, reasons, "text_text"))

    # settings
    sgroups = defaultdict(list)
    for s in settings:
        ds = (s.get("dataset") or {}).get("key") or ""
        if s.get("dataset_multi"):
            continue
        mk = (s.get("model") or {}).get("key") or ""
        sgroups[(s["metric"]["key"], ds, mk)].append(s)
    for k, ss in sgroups.items():
        if len(ss) < 2:
            continue
        for i in range(len(ss)):
            for j in range(i + 1, len(ss)):
                a, b = ss[i], ss[j]
                if a["evidence"] == b["evidence"] or a["_unit"] != b["_unit"]:
                    continue
                if agree(a, b):
                    pairs.append((a, b, "A", [], "setting_ok"))
                elif many_ds and not k[1]:
                    continue                              # several datasets: settings may differ per dataset
                else:
                    pairs.append((a, b, "B", ["Cùng tham số huấn luyện được ghi hai giá trị khác nhau; có thể là hai "
                                              "thí nghiệm khác nhau"], "setting"))

    findings = _findings(pairs, meta)
    blocks = _blocks(supported, pairs)
    n_text = sum(1 for t in text if t.get("model") and t.get("metric"))
    summary = {
        "n_values_facttagger": meta.get("n_values"),
        "n_values": meta.get("n_values"),
        "n_claims_checked": n_text,
        "n_table_cells": len(cells),
        "n_settings": len(settings),
        "n_supported": len(supported),
        "n_pairs_compared": len(supported) + sum(1 for p in pairs),
        "n_contradiction": sum(1 for f in findings if f["verdict"] == "contradiction"),
        "n_needs_review": sum(1 for f in findings if f["verdict"] == "needs_review"),
        "by_severity": dict(Counter(f["severity"] for f in findings)),
        "n_blocks_consistent": sum(1 for b in blocks if b["consistent"]),
        "n_list_aligned": n_aligned,
        "unresolved": dict(unresolved),
        "skipped": meta.get("skipped", {}),
    }
    for s in ("high", "medium", "low"):
        summary["by_severity"].setdefault(s, 0)
    return {"summary": summary, "findings": findings, "blocks": blocks,
            "supported": [_support_row(t, c) for t, c in supported]}


def _cell_key(c: dict) -> tuple:
    return ("cell", c["model"]["key"], c["metric"]["key"], (c.get("dataset") or {}).get("key") or "",
            (c.get("split") or {}).get("key") or "", tuple(c.get("conditions") or ()),
            (c.get("table") or {}).get("table_id"))


def _support_row(t: dict, c: dict) -> dict:
    return {"text": _claim_out(t, 0, False), "cell": _claim_out(c, 0, False), "value": display(t),
            "metric": t["metric"]["text"], "model": t["model"]["text"]}


def _findings(pairs: list, meta: dict) -> list[dict]:
    """Union pairs into keys; a key with disagreeing values becomes one finding."""
    bad = [p for p in pairs if p[4] in ("text_table", "text_table_near", "text_text", "setting")]
    ok = [p for p in pairs if p[4] in ("text_text_ok", "setting_ok")]
    # one finding per "anchor": the table cell (text vs table) or the text key (text vs text)
    groups: dict[tuple, dict] = {}

    def gkey(a, b, kind):
        if kind.startswith("text_table"):
            return ("t",) + _cell_key(b)
        if kind == "setting":
            return ("s", a["metric"]["key"], (a.get("dataset") or {}).get("key") or "")
        return ("x", a["model"]["key"], a["metric"]["key"], (a.get("dataset") or {}).get("key") or "",
                (a.get("split") or {}).get("key") or "")

    for a, b, tier, reasons, kind in bad:
        k = gkey(a, b, kind)
        g = groups.setdefault(k, {"claims": {}, "pairs": [], "kind": kind})
        g["claims"][a["claim_id"]] = a
        g["claims"][b["claim_id"]] = b
        g["pairs"].append((a, b, tier, reasons))
    for a, b, tier, reasons, kind in ok:
        for k, g in groups.items():
            if a["claim_id"] in g["claims"] or b["claim_id"] in g["claims"]:
                g["claims"][a["claim_id"]] = a
                g["claims"][b["claim_id"]] = b
    out = []
    for k, g in groups.items():
        cl = list(g["claims"].values())
        # clusters of agreeing values
        parent = {c["claim_id"]: c["claim_id"] for c in cl}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for i in range(len(cl)):
            for j in range(i + 1, len(cl)):
                if comparable(cl[i], cl[j]) and agree(cl[i], cl[j]):
                    parent[find(cl[i]["claim_id"])] = find(cl[j]["claim_id"])
        clusters = defaultdict(list)
        for c in cl:
            clusters[find(c["claim_id"])].append(c)
        if len(clusters) < 2:
            continue
        ordered = sorted(clusters.values(), key=lambda cs: (-len(cs), -sum(c["record_kind"] == "table" for c in cs)))
        main = ordered[0]
        # the table cell is the reference when sizes tie: the sentence is the outlier
        cluster_of = {}
        for idx, cs in enumerate(ordered):
            for c in cs:
                cluster_of[c["claim_id"]] = idx
        tiers = [p[2] for p in g["pairs"]]
        tier = "A" if "A" in tiers else "B"
        best = next((p for p in g["pairs"] if p[2] == tier), g["pairs"][0])
        a, b = best[0], best[1]
        conf = round(min(a.get("conf", 0.5), b.get("conf", 0.5)) * (1.0 if tier == "A" else 0.6), 3)
        kinds = {c.get("section_kind") for c in cl}
        summary_side = any(kk in SUMMARY_KINDS for kk in kinds)
        result_side = "table" in kinds or bool(kinds & {"experiments", "discussion", "method", "other"})
        if tier == "A":
            severity = "high" if summary_side and result_side else "medium"
            verdict = "contradiction"
            rule = "C-NUM-01"
        else:
            severity, verdict, rule = "low", "needs_review", "C-NUM-02"
        if g["kind"] == "setting":
            rule = "C-SET-01"
        ref = main[0]
        metric_text = ref["metric"]["text"]
        model_text = next((c["model"]["text"] for c in cl if c["record_kind"] == "table"),
                          (ref.get("model") or {}).get("text") or "")
        ds_text = next(((c.get("dataset") or {}).get("text") for c in cl if c.get("dataset")), None)
        split_text = next(((c.get("split") or {}).get("key") for c in cl if c.get("split")), None)
        vals = []
        for idx, cs in enumerate(ordered):
            vals.append({"cluster": idx, "value": round(value_on_scale(cs[0]), 6), "unit": cs[0]["_unit"],
                         "display": display(cs[0]), "n_claims": len(cs)})
        diff = max(value_on_scale(c) for c in cl) - min(value_on_scale(c) for c in cl)
        tol = max(c["_num"].resolution * c["_factor"] / 2 for c in cl)
        unit = ref["_unit"]
        if g["kind"] == "setting":
            title = f"{metric_text}: {' vs '.join(v['display'] for v in vals)}"
            msg = (f"Tham số “{metric_text}” được ghi {len(vals)} giá trị khác nhau "
                   f"({', '.join(v['display'] for v in vals)}). Kiểm tra xem đây là hai thí nghiệm khác nhau hay lỗi gõ.")
        else:
            what = " · ".join(x for x in (model_text, ds_text, metric_text, split_text) if x)
            title = f"{what}: {' vs '.join(v['display'] for v in vals)}"
            msg = (f"{metric_text} của {model_text}" + (f" trên {ds_text}" if ds_text else "") +
                   f" được nêu {len(vals)} giá trị không khớp nhau: " +
                   "; ".join(f"{v['display']} ({', '.join(location_label(c) for c in ordered[v['cluster']][:3])})"
                             for v in vals) + ".")
        claims_out = []
        for c in sorted(cl, key=lambda c: (cluster_of[c["claim_id"]], c["page"])):
            claims_out.append(_claim_out(c, cluster_of[c["claim_id"]], cluster_of[c["claim_id"]] > 0))
        reasons = list(dict.fromkeys(r for p in g["pairs"] for r in p[3]))
        fp_key = "|".join(x or "" for x in (ref["metric"]["key"], (ref.get("model") or {}).get("key", ""),
                                             (ref.get("dataset") or {}).get("key") if ref.get("dataset") else "",
                                             split_text or ""))
        outlier = next((c for c in cl if cluster_of[c["claim_id"]] > 0), cl[0])
        out.append({
            "finding_id": "", "module": "consistency", "rule_id": rule, "verdict": verdict, "severity": severity,
            "platform_severity": SEVERITY_TO_PLATFORM[severity], "confidence": conf, "tier": tier,
            "fingerprint": f"consistency|{g['kind'].split('_')[0]}|{fp_key}",
            "key": {"model": model_text, "dataset": ds_text, "metric": metric_text, "split": split_text},
            "title": title, "message": msg, "values": vals,
            "difference": {"max_abs": round(diff, 6), "unit": unit, "tolerance": round(tol, 6),
                           "label": magnitude_label(diff, unit)},
            "claims": claims_out,
            "pairs": [{"a": p[0]["claim_id"], "b": p[1]["claim_id"], "tier": p[2], "reasons": p[3]} for p in g["pairs"]],
            "reasons": reasons, "page": outlier["page"], "evidence_text": outlier.get("evidence", "")[:300],
            "kind": g["kind"],
        })
    rank_v = {"contradiction": 0, "needs_review": 1}
    rank_s = {"high": 0, "medium": 1, "low": 2}
    out.sort(key=lambda f: (rank_v[f["verdict"]], rank_s[f["severity"]], -f["confidence"], f["page"] or 0))
    seen = Counter()
    for k, f in enumerate(out):
        f["finding_id"] = f"C-{k + 1:04d}"
        seen[f["fingerprint"]] += 1
        f["fingerprint"] += f"#{seen[f['fingerprint']]}"
    return out


def _claim_out(c: dict, cluster: int, outlier: bool) -> dict:
    n: Number = c["_num"]
    hl = []
    for b in (c.get("boxes") or ([(c["page"], c["bbox"])] if c.get("bbox") else [])):
        hl.append({"page": b[0], "bbox_pdf": b[1], "role": "VALUE", "text": c["value_text"], "source": "direct"})
    for role in ("metric", "model", "dataset", "split"):
        s = c.get(role)
        if s and s.get("bbox"):
            hl.append({"page": s.get("page", c["page"]), "bbox_pdf": s["bbox"], "role": role.upper(),
                       "text": s.get("text"), "source": "inherited" if s.get("how") in ("previous_sentence", "caption")
                       else "direct", "conf": s.get("conf")})
    if c["record_kind"] == "table" and (c.get("table") or {}).get("caption_bbox"):
        hl.append({"page": c["table"]["page"], "bbox_pdf": c["table"]["caption_bbox"], "role": "CAPTION",
                   "text": c["table"]["table_label"], "source": "inherited"})
    ev = c.get("evidence", "")
    span = c.get("evidence_span")
    return {
        "claim_id": c["claim_id"], "fact_id": c.get("fact_id"), "value_id": c.get("value_id"),
        "source": c.get("source"), "value_text": c["value_text"], "value": round(n.value * c["_factor"], 6),
        "unit": c["_unit"], "std": n.std, "display": display(c),
        "normalization": "fraction→%" if c["_factor"] == 100 else None,
        "cluster": cluster, "is_outlier": outlier, "page": c["page"], "bbox_pdf": c.get("bbox"),
        "section_kind": c.get("section_kind"), "section_title": c.get("section_title"),
        "record_kind": c["record_kind"], "table": c.get("table"), "location_label": location_label(c),
        "metric": (c.get("metric") or {}).get("text"), "model": (c.get("model") or {}).get("text"),
        "dataset": (c.get("dataset") or {}).get("text"), "split": (c.get("split") or {}).get("key"),
        "conditions": c.get("conditions") or [],
        "markers": {"bound": n.bound, "aggregate": (c.get("markers") or {}).get("aggregate")},
        "needs_review": bool(c.get("needs_review")), "status": c.get("status"), "confidence": c.get("conf"),
        "caveats": _caveats(c), "evidence": ev[:600], "evidence_span": span if span and span[1] <= 600 else None,
        "highlights": hl, "cell_fact": c.get("cell_fact"),
    }


def _blocks(supported: list, pairs: list) -> list[dict]:
    """Every key with >= 2 claims (agreeing ones too), for the "Đã khớp" list and debugging."""
    out = {}
    for t, c in supported:
        k = _cell_key(c)
        b = out.setdefault(k, {"key": {"model": c["model"]["text"], "metric": c["metric"]["text"],
                                       "dataset": (c.get("dataset") or {}).get("text"),
                                       "split": (c.get("split") or {}).get("key")},
                               "claims": {}, "consistent": True})
        b["claims"][t["claim_id"]] = t
        b["claims"][c["claim_id"]] = c
    for a, bb, tier, reasons, kind in pairs:
        if kind.endswith("_ok"):
            k = ("text", (a.get("model") or {}).get("key"), a["metric"]["key"])   # settings have no model
            blk = out.setdefault(k, {"key": {"model": a["model"]["text"] if a.get("model") else None,
                                             "metric": a["metric"]["text"],
                                             "dataset": (a.get("dataset") or {}).get("text"), "split": None},
                                     "claims": {}, "consistent": True})
            blk["claims"][a["claim_id"]] = a
            blk["claims"][bb["claim_id"]] = bb
        else:
            for k, blk in out.items():
                if a["claim_id"] in blk["claims"] or bb["claim_id"] in blk["claims"]:
                    blk["consistent"] = False
    res = []
    for blk in out.values():
        cl = list(blk["claims"].values())
        res.append({"key": blk["key"], "n_claims": len(cl), "consistent": blk["consistent"],
                    "values": sorted({display(c) for c in cl}),
                    "locations": [location_label(c) for c in cl],
                    "claim_ids": [c["claim_id"] for c in cl]})
    return res
