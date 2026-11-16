"""Text ↔ text: the same improvement of the paper's own method reported twice with different numbers.

"the proposal can still achieve 8% error reduction" (abstract, class-imbalanced setting) vs "the DualMatch can still
achieve 6% error reduction compared with the FixMatch" (introduction, class-imbalanced task). Changes (relative
values) are left out by the result extractors, so they are compared here, sentence against sentence:

* the change is said of the paper's own method ("we", "our", "the proposal", or its name),
* both name the same kind of change (error reduction, improvement, gain, speed-up ...),
* the reference ("compared with FixMatch") is the same, or one sentence names none,
* both share a rare word of the paper (the setting: "class-imbalanced", "Cityscapes") and name no different dataset.
A mismatch is a review-level finding; equal values are supported.
"""
from __future__ import annotations

import re
from collections import Counter

from . import vocab as V
from .checker import _claim_out
from .numbers import parse_number

CHANGE = re.compile(r"(?P<val>\d+(?:\.\d+)?)\s*%\s*(?:(?:absolute|relative|top-1|mean|average|overall)\s+)?"
                    r"(?P<noun>error\s+reduction|error\s+rate\s+reduction|reduction|improvement|gain|increase|boost|"
                    r"speed-?up|decrease|drop)\b", re.I)
REF = re.compile(r"\b(?:compared\s+(?:with|to)|over|than|relative\s+to|against)\s+(?:the\s+)?(?P<ref>[A-Z][\w+-]*)")
OWN = re.compile(r"\b(?:we|our|ours|the\s+proposal|the\s+proposed\s+\w+|this\s+(?:method|approach|framework))\b", re.I)
WORD = re.compile(r"[A-Za-z][A-Za-z0-9-]{3,}")
COMMON = {"achieve", "achieves", "achieved", "error", "reduction", "improvement", "compared", "with", "method", "methods",
          "still", "even", "more", "challenging", "setting", "dataset", "datasets", "proposal", "proposed", "model",
          "models", "performance", "results", "result", "significantly", "state", "with", "which", "that", "this",
          "these", "than", "over", "from", "their", "approach", "while", "additionally", "moreover", "furthermore",
          "however", "notably", "specifically", "overall", "also", "finally", "particular", "addition", "further",
          "best", "baseline", "baselines", "other", "against", "compared", "obtain", "obtains", "reach", "reaches"}


def _noun(n: str) -> str:
    n = n.lower().replace("-", "")
    return "error_reduction" if "error" in n else {"speedup": "speedup", "decrease": "reduction", "drop": "reduction"}.get(n, n)


def check(sents, own_names: set[str], vocab) -> tuple[list[dict], list[dict]]:
    freq = Counter(w.lower() for s in sents for w in set(WORD.findall(s.text)))
    own_rx = re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(n) for n in own_names) + r")(?![\w])", re.I) if own_names else None
    ments = []
    for k, s in enumerate(sents):
        if s.section_kind in ("related_work", "references", "back"):
            continue
        prev_end = 0
        for m in CHANGE.finditer(s.text):
            # the setting of a value is said between the previous value and this one ("..., even in a more
            # challenging class-imbalanced setting, the proposal can still achieve 8% error reduction")
            seg = s.text[prev_end:m.end()]
            before = s.text[:m.start()]
            prev_end = m.end()
            if not (OWN.search(before) or (own_rx and own_rx.search(before))):
                continue
            after = re.split(r"[;,]|\band\b", s.text[m.end():m.end() + 80])[0]
            clause = re.split(r"[;,]", seg)[-1]               # "compared with SOTA methods, even ..., 8%": not 8%'s
            ref = REF.search(after) or REF.search(clause)
            words = {w.lower() for w in WORD.findall(seg)} - COMMON
            limit = max(8, 0.06 * len(sents))               # setting words: not the paper's everyday vocabulary
            rare = {w for w in words if freq[w] <= limit and not (own_rx and own_rx.fullmatch(w))}
            ds = {d[2] for d in vocab.dataset_mentions(s.text)} if hasattr(vocab, "dataset_mentions") else set()
            num = parse_number(m.group("val") + "%")
            if num is None:
                continue
            ments.append({"k": k, "s": s, "m": m, "num": num, "noun": _noun(m.group("noun")),
                          "ref": V.norm(ref.group("ref")) if ref else None, "rare": rare, "ds": ds})
    findings, supported, seen = [], [], set()
    for i, a in enumerate(ments):
        for b in ments[i + 1:]:
            if a["k"] == b["k"] or a["noun"] != b["noun"]:
                continue
            if a["ref"] and b["ref"] and a["ref"] != b["ref"]:
                continue
            if a["ds"] and b["ds"] and not (a["ds"] & b["ds"]):
                continue
            shared = a["rare"] & b["rare"]
            if not shared:
                continue
            lo, hi = sorted((a["num"].value, b["num"].value))
            if lo <= 0 or hi / lo > 1.5:
                continue                                     # "20.2%" and "6.0%": two different improvements
            if abs(a["num"].value - b["num"].value) < 1e-9:
                supported.append((a, b))
                continue
            key = (a["k"], b["k"])
            if key in seen:
                continue
            seen.add(key)
            ca, cb = _claim(a), _claim(b)
            findings.append({
                "finding_id": "", "module": "consistency", "rule_id": "C-REL-01", "verdict": "needs_review",
                "severity": "medium", "platform_severity": "warning", "confidence": 0.6, "tier": "B",
                "fingerprint": f"consistency|rel|{a['k']}|{b['k']}", "key": {},
                "title": f"Mức cải thiện của phương pháp · {a['m'].group('noun')}: {a['m'].group('val')}% vs {b['m'].group('val')}%",
                "message": (f"Hai câu nêu cùng mức “{a['m'].group('noun')}” của phương pháp của bài"
                            + (f" so với {a['ref'] or b['ref']}" if (a['ref'] or b['ref']) else "")
                            + f" trong cùng thiết lập ({', '.join(sorted(shared)[:3])}) nhưng khác số."),
                "values": [{"cluster": 0, "display": ca["display"], "n_claims": 1},
                           {"cluster": 1, "display": cb["display"], "n_claims": 1}],
                "difference": {"label": "chênh"}, "claims": [ca, cb], "pairs": [],
                "reasons": ["So câu với câu (mức thay đổi), cùng thiết lập theo từ hiếm chung"],
                "page": ca["page"], "evidence_text": a["s"].text[:300], "kind": "text_text"})
    return findings, supported


def _claim(x) -> dict:
    s, m = x["s"], x["m"]
    st, en = m.start("val"), m.end("val") + 1
    boxes = s.boxes(st, en)
    page, bbox = boxes[0] if boxes else (s.page, None)
    c = {"claim_id": f"r{x['k']}_{st}", "record_kind": "text", "source": "rules", "page": page, "bbox": bbox,
         "boxes": boxes, "value_text": m.group("val") + "%", "_num": x["num"], "_factor": 1, "_unit": "%",
         "section_kind": s.section_kind, "section_title": s.section_title, "evidence": s.text, "evidence_span": [st, en],
         "metric": {"key": "change:" + x["noun"], "text": m.group("noun")}, "model": {"key": "__ours__", "text": "ours"},
         "dataset": None, "split": None, "role": "relative_change"}
    return _claim_out(c, 0, False)
