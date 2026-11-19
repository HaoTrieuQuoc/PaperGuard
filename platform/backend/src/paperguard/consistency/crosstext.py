"""Phase 4C: text <-> text consistency between claim frames of different sentences.

    findings, outcomes = check(frames)

Two observations are compared only when their experiment identities are compatible. Identity per observation (its
own context over the frame's shared context, claim_frames._ctx_of):

  method      required on both; equal (normalised; "our method" = the paper's own name)
  metric      required on both; same metric key (vocab) or same normalised text
  dataset     required on both; equal. A dataset stated on one side only is NOT treated as equal -> unresolved
  variant     model_variant / training_configuration / condition: equal sets; stated on one side only -> unresolved
  aggregation equal or absent on both
  split       equal when stated on both; different -> not comparable. Not stated on both sides is allowed but written
              in the outcome ("split not reported on either side"): it is never silently taken as equal.

Outcomes: not_comparable (a field known on both sides differs), unresolved (a required field missing), consistent
(same identity, equal values within rounding: anchor.num_agree), inconsistent (same identity, typo-like values:
near miss / one digit off). Same identity with otherwise different values stays unresolved (two runs of one setting
are often reported differently, e.g. best vs mean): no finding.
Only inconsistent pairs become findings ("C-TXT-01", needs_review). Numbers are compared with the existing helpers
(anchor.num_agree, numbers.near_miss); checker.py is not changed.
"""
from __future__ import annotations

import re

from . import vocab as V

ENABLED = True

IDENTITY = ("model", "metric", "evaluation_dataset")
VARIANT_FIELDS = ("model_variant", "training_configuration", "condition")


def _norm_model(v, own: set) -> str:
    from .claim_frames import OURS
    if v == OURS:
        return "__ours__"
    n = V.norm(str(v))
    return "__ours__" if n in own else n


def _metric_key(v) -> str:
    from .anchor import _metric_keys
    ks = _metric_keys(str(v))
    return ",".join(sorted(ks)) if ks else V.norm(str(v))


def identity(frame, k, own: set) -> dict:
    from .claim_frames import _ctx_of
    ctx = _ctx_of(frame, k)
    out = {}
    for f, fn in (("model", lambda v: _norm_model(v, own)), ("metric", _metric_key),
                  ("evaluation_dataset", lambda v: V.norm(re.sub(r"\s+(?:dataset|benchmark)s?$", "", str(v), flags=re.I))),
                  ("split", lambda v: V.norm(str(v))), ("aggregation", lambda v: V.norm(str(v)))):
        fld = ctx.get(f)
        out[f] = fn(fld.value) if fld is not None and fld.known else None
    out["variant"] = frozenset(V.norm(str(ctx[f].value)) for f in VARIANT_FIELDS
                               if f in ctx and ctx[f].known and not str(ctx[f].value).startswith("__"))
    return out


def compatible(a: dict, b: dict) -> tuple[str, list]:
    """("compatible" | "not_comparable" | "unresolved", reasons)."""
    reasons = []
    for f in IDENTITY:
        if a[f] is not None and b[f] is not None and a[f] != b[f]:
            return "not_comparable", [f"{f} differs"]
    for f in IDENTITY:
        if a[f] is None or b[f] is None:
            return "unresolved", [f"{f} not stated on {'both sides' if a[f] is None and b[f] is None else 'one side'}"]
    if a["variant"] != b["variant"]:
        if a["variant"] and b["variant"]:
            return "not_comparable", ["variant differs"]
        return "unresolved", ["variant stated on one side only"]
    if a["aggregation"] != b["aggregation"]:
        return ("not_comparable" if a["aggregation"] and b["aggregation"] else "unresolved"), ["aggregation"]
    if a["split"] and b["split"] and a["split"] != b["split"]:
        return "not_comparable", ["split differs"]
    if a["split"] is None and b["split"] is None:
        reasons.append("split not reported on either side")
    elif (a["split"] is None) != (b["split"] is None):
        return "unresolved", ["split stated on one side only"]
    return "compatible", reasons


def check(frames) -> tuple[list[dict], list[dict]]:
    from .anchor import num_agree
    from .claim_frames import _typo_like
    if not ENABLED:
        return [], []
    obs = []
    for f in frames:
        if f.claim_type in ("numerical_range", "unknown"):
            continue
        own = getattr(f, "_own", set())
        for k, o in enumerate(f.observations):
            n = f._vals[k][2]
            if n.decimals == 0 and n.value < 100 and "%" not in (n.unit or ""):
                continue                                       # small integers: counts, settings
            obs.append((f, k, n, identity(f, k, own)))
    outcomes, findings, seen = [], [], set()
    for i, (fa, ka, na, ia) in enumerate(obs):
        for fb, kb, nb, ib in obs[i + 1:]:
            if fa.sentence_id == fb.sentence_id:
                continue
            if not (num_agree(na, nb) or _typo_like(na, nb)):
                continue                                       # far values: not a candidate pair (not reported)
            status, why = compatible(ia, ib)
            if status == "compatible":
                status = "consistent" if num_agree(na, nb) else "inconsistent"
            rec = {"a": {"frame": fa.claim_id, "value": fa.observations[ka].text, "page": fa.observations[ka].provenance.get("page")},
                   "b": {"frame": fb.claim_id, "value": fb.observations[kb].text, "page": fb.observations[kb].provenance.get("page")},
                   "outcome": status, "reasons": why,
                   "identity": {k: (sorted(v) if isinstance(v, frozenset) else v) for k, v in ia.items()}}
            outcomes.append(rec)
            if status == "inconsistent" and (fa.claim_id, fb.claim_id) not in seen:
                seen.add((fa.claim_id, fb.claim_id))
                findings.append(_finding(fa, ka, fb, kb, ia, why))
    return findings, outcomes


def _claim(frame, k) -> dict:
    from .checker import _claim_out
    sent = frame._sent
    s, e, n = frame._vals[k]
    boxes = sent.boxes(s, e)
    page, bbox = boxes[0] if boxes else (sent.page, None)
    from .claim_frames import _ctx_of
    ctx = _ctx_of(frame, k)
    c = {"claim_id": f"x{frame.sentence_id}_{s}", "record_kind": "text", "source": "cross_text", "page": page,
         "bbox": bbox, "boxes": boxes, "value_text": sent.text[s:e], "_num": n, "_factor": 1,
         "_unit": "%" if "%" in (n.unit or "") else "", "section_kind": sent.section_kind,
         "section_title": sent.section_title, "evidence": sent.text, "evidence_span": [s, e],
         "metric": {"key": "frame:" + str(ctx["metric"].value), "text": str(ctx["metric"].value)},
         "model": {"key": V.norm(str(ctx["model"].value)), "text": str(ctx["model"].value)},
         "dataset": {"key": V.norm(str(ctx["evaluation_dataset"].value)), "text": str(ctx["evaluation_dataset"].value)},
         "split": None, "role": "absolute_result"}
    return _claim_out(c, 0, False)


def _finding(fa, ka, fb, kb, ident, why) -> dict:
    ca, cb = _claim(fa, ka), _claim(fb, kb)
    note = f"; {'; '.join(why)}" if why else ""
    return {"finding_id": "", "module": "consistency", "rule_id": "C-TXT-01", "verdict": "needs_review",
            "severity": "medium", "platform_severity": "warning", "confidence": 0.6, "tier": "B",
            "fingerprint": f"consistency|txt|{fa.claim_id}|{fb.claim_id}", "key": {},
            "title": f"{ca['model']['text'] if isinstance(ca.get('model'), dict) else ''} · "
                     f"{ident['evaluation_dataset']} · {ident['metric']}: {ca['display']} vs {cb['display']}",
            "message": ("Hai câu nêu cùng thí nghiệm (cùng phương pháp, dataset, metric và biến thể) với hai số chỉ lệch "
                        "kiểu gõ nhầm" + note + "."),
            "values": [{"cluster": 0, "display": ca["display"], "n_claims": 1},
                       {"cluster": 1, "display": cb["display"], "n_claims": 1}],
            "difference": {"label": "chênh"}, "claims": [ca, cb], "pairs": [],
            "reasons": ["So câu với câu theo danh tính thí nghiệm (claim frame)"],
            "page": ca["page"], "evidence_text": fa._sent.text[:300], "kind": "text_text"}
