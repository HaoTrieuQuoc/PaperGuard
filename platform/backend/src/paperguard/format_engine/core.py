"""Rule engine core: registry, findings, and the runner that turns PaperIR + template into a report.

A rule is a function ``fn(ctx) -> Outcome``. It reads only PaperIR, gets its thresholds from the template
(``ctx.p``) and returns findings with page + bbox evidence. The runner distinguishes four states, as the
project brief requires: pass, fail, not applicable (nothing to check, e.g. no tables) and disabled.
"""
from __future__ import annotations

import time
import traceback
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

SEVERITY_WEIGHT = {"error": 5, "warning": 2, "info": 1}
CATEGORIES = {
    "page": "Trang & bố cục",
    "front": "Phần đầu bài",
    "sections": "Đề mục",
    "captions": "Hình & bảng",
    "equations": "Công thức",
    "typography": "Kiểu chữ & font",
    "references": "Tài liệu tham khảo",
    "writing": "Cách viết",
}


@dataclass
class Evidence:
    page: int
    bbox: list | None = None
    text: str | None = None
    block: str | None = None


@dataclass
class Finding:
    message: str
    evidence: list = field(default_factory=list)
    expected: str | None = None
    actual: str | None = None
    severity: str | None = None          # None -> the rule's severity
    confidence: float = 1.0
    suggestion: str | None = None


@dataclass
class Outcome:
    findings: list = field(default_factory=list)
    measured: str | None = None          # what was measured, shown even when the rule passes
    na: str | None = None                # reason the rule does not apply


@dataclass
class RuleSpec:
    id: str
    category: str
    title: str
    description: str
    reference: str
    severity: str
    fn: object


RULES: dict[str, RuleSpec] = {}


def rule(id, category, title, description, reference, severity="warning"):
    def deco(fn):
        RULES[id] = RuleSpec(id, category, title, description, reference, severity, fn)
        return fn
    return deco


def ev(obj, text=None) -> Evidence:
    """Evidence from any PaperIR item that has page/bbox (dict) or a Block."""
    if isinstance(obj, dict):
        return Evidence(obj.get("page"), obj.get("bbox"), text if text is not None else _short(obj.get("text")),
                        obj.get("block") or obj.get("id"))
    return Evidence(obj.page, obj.bbox, text if text is not None else _short(obj.text), obj.id)


def _short(t, n=160):
    if t is None:
        return None
    return t if len(t) <= n else t[:n - 1] + "…"


class Context:
    def __init__(self, ir: dict, template: dict):
        self.ir = ir
        self.template = template
        self._params = {}

    def p(self, rule_id: str) -> dict:
        return self.template.get("rules", {}).get(rule_id, {}) or {}

    def blocks(self, *labels):
        return [b for b in self.ir["blocks"] if not labels or b.label in labels]


def load_template(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as f:
        t = yaml.safe_load(f)
    t["_path"] = str(path)
    return t


def run_rules(ir: dict, template: dict) -> dict:
    from . import rules  # noqa: F401  (registers every rule)
    from .guides import GUIDES

    ctx = Context(ir, template)
    # Standard mode: only `core` rules are scored, `disabled` rules do not run. Strict mode: all rules run and count.
    strict = template.get("mode") == "strict"
    core = None if strict else template.get("core")          # None -> every rule is core (scored)
    off = set() if strict else set(template.get("disabled") or [])
    # checked by another module (e.g. duplicate references by References): never run twice, not even in strict mode
    elsewhere = template.get("elsewhere") or {}
    merged = template.get("merged") or {}                    # old rule id -> the rule that now checks it
    system = set(template.get("system") or [])               # preconditions: a banner, never scored
    warnings = []
    results, findings = [], []
    t0 = time.time()
    reject_on = [r for r in (template.get("reject_on") or []) if r in RULES]
    rejected = None
    order = reject_on + [r for r in RULES if r not in reject_on]
    for rid in order:
        spec = RULES[rid]
        if rejected:                        # wrong template: the remaining checks would only repeat that error
            results.append({"rule_id": rid, "tier": "core" if core is None or rid in core else "advisory",
                            "category": spec.category, "title": spec.title, "description": spec.description,
                            "reference": spec.reference, "severity": spec.severity, "status": "not_applicable",
                            "measured": None, "reason": "Không kiểm tra: bài không đúng mẫu LNCS",
                            "finding_ids": [], "guide": GUIDES.get(rid)})
            continue
        cfg = ctx.p(rid)
        forced = bool(cfg.get("force"))             # an option the user set for this paper (e.g. a page limit)
        tier = "core" if core is None or rid in core or forced else "advisory"
        # advisory rules are style suggestions: always shown as "info" and never counted in the score
        severity = cfg.get("severity", spec.severity) if tier == "core" else "info"
        res = {"rule_id": rid, "tier": tier, "category": spec.category, "title": spec.title, "description": spec.description,
               "reference": spec.reference, "severity": severity, "status": "pass", "measured": None,
               "reason": None, "finding_ids": [], "guide": GUIDES.get(rid)}
        if rid in elsewhere:
            res["status"], res["reason"], res["owner"] = "disabled", f"Đã kiểm tra ở module {elsewhere[rid]}", elsewhere[rid]
            results.append(res)
            continue
        if rid in merged:
            res["status"], res["reason"], res["merged_into"] = "disabled", f"Đã gộp vào rule {merged[rid]}", merged[rid]
            results.append(res)
            continue
        if rid in system:
            tier = res["tier"] = "advisory"             # shown as a suggestion; the banner says why it matters
            severity = res["severity"] = "info"
            res["system"] = True
        if cfg.get("enabled", True) is False or (rid in off and not forced):
            res["status"] = "disabled"
            res["reason"] = "Chỉ kiểm tra ở chế độ nghiêm ngặt" if rid in off else "Đã tắt cho bài này"
            results.append(res)
            continue
        try:
            out = spec.fn(ctx) or Outcome()
        except Exception as e:  # a broken rule must not take the whole report down
            res["status"], res["reason"] = "error", f"{type(e).__name__}: {e}"
            res["trace"] = traceback.format_exc(limit=3)
            results.append(res)
            continue
        res["measured"] = out.measured
        if out.na:
            res["status"], res["reason"] = "not_applicable", out.na
        elif out.findings:
            res["status"] = "fail"
            if rid in system:
                warnings.append({"rule_id": rid, "title": spec.title, "message": out.findings[0].message,
                                 "count": len(out.findings)})
            if tier == "core" and all(f.severity == "info" for f in out.findings):
                # a required rule that only found a style hint (e.g. "Abstract—" instead of "Abstract.") is a
                # suggestion for this paper: shown, not scored
                tier = res["tier"] = "advisory"
            for f in out.findings:
                fid = f"F-{len(findings) + 1:04d}"
                d = asdict(f)
                d.update(finding_id=fid, rule_id=rid, category=spec.category, rule_title=spec.title,
                         severity=(f.severity or severity) if tier == "core" else "info", tier=tier)
                findings.append(d)
                res["finding_ids"].append(fid)
            if rid in reject_on:
                rejected = {
                    "code": "WRONG_TEMPLATE",
                    "rule_id": rid,
                    "stage": "format",
                    "label": "Sai mẫu",
                    "title": spec.title,
                    "message": out.findings[0].message,
                }
        results.append(res)
    results.sort(key=lambda r: list(RULES).index(r["rule_id"]))      # report order stays the registry order
    applicable = [r for r in results if r["status"] in ("pass", "fail") and r["tier"] == "core"]
    total_w = sum(SEVERITY_WEIGHT[r["severity"]] for r in applicable)
    pass_w = sum(SEVERITY_WEIGHT[r["severity"]] for r in applicable if r["status"] == "pass")
    by_sev = {s: sum(1 for f in findings if f["severity"] == s) for s in SEVERITY_WEIGHT}
    # one issue = one failing rule, counted at its worst finding (what the UI lists and the user fixes)
    rank = list(SEVERITY_WEIGHT)
    issues = {s: 0 for s in SEVERITY_WEIGHT}
    for r in results:
        if r["status"] == "fail":
            sevs = [f["severity"] for f in findings if f["rule_id"] == r["rule_id"]]
            issues[min(sevs, key=rank.index)] += 1
    by_cat = {}
    for c, name in CATEGORIES.items():
        rs = [r for r in results if r["category"] == c and r["tier"] == "core"]   # scored rules only
        by_cat[c] = {"name": name, "rules": len(rs), "pass": sum(r["status"] == "pass" for r in rs),
                     "fail": sum(r["status"] == "fail" for r in rs),
                     "not_applicable": sum(r["status"] == "not_applicable" for r in rs),
                     "findings": sum(1 for f in findings if f["category"] == c)}
    return {
        "template": {k: template.get(k) for k in ("template_id", "name", "version", "description")},
        "mode": "strict" if strict else "standard",
        "rejected": rejected,               # set when the paper does not follow the template at all
        "warnings": warnings,               # a precondition failed (e.g. scanned pages): results may be incomplete
        "score": round(100.0 * pass_w / total_w, 1) if total_w else None,
        "summary": {"rules": len(results), "pass": sum(r["status"] == "pass" for r in results),
                    "fail": sum(r["status"] == "fail" for r in results),
                    "not_applicable": sum(r["status"] == "not_applicable" for r in results),
                    "disabled": sum(r["status"] == "disabled" for r in results),
                    "error": sum(r["status"] == "error" for r in results),
                    "findings": len(findings), "by_severity": by_sev, "issues_by_severity": issues,
                    "core": {"rules": sum(r["tier"] == "core" for r in results), "applicable": len(applicable),
                             "pass": sum(r["status"] == "pass" for r in applicable),
                             "fail": sum(r["status"] == "fail" for r in applicable)}},
        "categories": by_cat,
        "rules": results,
        "findings": findings,
        "elapsed_ms": round((time.time() - t0) * 1000, 1),
    }
