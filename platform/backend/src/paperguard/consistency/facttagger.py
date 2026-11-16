"""Bridge to FactTagger (PG_M2_LUKE, LUKE-large NER + RE/FACT).

Two directions:

* `export_word_table` writes the word table FactTagger takes as input for one paper
  (`<job>/facttagger/input/<paper_id>_words.csv`), straight from PaperGuard's own parse + LayoutNet labels, so FactTagger
  can be run on Kaggle or locally without re-parsing the PDF.
* `load` + `to_claims` read FactTagger's output (`<paper_id>_fact.json`, optionally `<paper_id>_ner.json`) and turn
  its facts into the claims the checker compares.

FactTagger's exact field names are taken from the project notes (MODEL2_CONTRACT.md, code 2.2.0) and read tolerantly:
every field is looked up under a few spellings, and anything missing becomes a warning in consistency.json instead
of an error. Check `WORD_TABLE_COLUMNS` and `_FIELD` against MODEL2_CONTRACT.md once the package is downloaded.

Hybrid rule: facts whose VALUE sits inside a table are left to the rule-based table reader (it knows the row,
column, header and caption, which FactTagger's output does not carry); FactTagger supplies the sentence facts.
"""
from __future__ import annotations

import csv
import json
import re
from collections import Counter
from pathlib import Path

from . import vocab as V
from .document import Word
from .numbers import parse_number

# word table columns (FactTagger input); key = (page, order) like FactTagger's entity word_orders
WORD_TABLE_COLUMNS = ["paper_id", "page", "order", "text", "x0", "y0", "x1", "y1", "pdf_x0", "pdf_y0", "pdf_x1",
                      "pdf_y1", "source_block", "source_line", "layout_label", "region"]

def _region(label: str, bbox, ph: float, in_refs: bool) -> str:
    if in_refs or label == "references_block":
        return "references"
    if label == "ignore" and (bbox[3] < 0.09 * ph or bbox[1] > 0.91 * ph):
        return "header_footer"
    return {"section_heading": "heading", "title": "heading", "author_block": "author",
            "equation": "equation_line", "figure": "figure_body"}.get(label, "body")


def export_word_table(paper: dict, words, out_csv, paper_id=None) -> int:
    sizes = {p["page"]: (p["width"], p["height"]) for p in paper["pages"]}
    out_csv = Path(out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    pid = paper_id or Path(paper.get("file_name") or "paper").stem
    n, in_refs = 0, False
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(WORD_TABLE_COLUMNS)
        for page in sorted(words):
            pw, ph = sizes.get(page, (595.0, 842.0))
            for wd in words[page]:
                if wd.label == "references_block":
                    in_refs = True
                b = wd.bbox
                nb = [min(1000, max(0, int(round(1000 * v / s)))) for v, s in zip(b, (pw, ph, pw, ph))]
                lab = "ignore" if wd.label == "ignore" else wd.label
                w.writerow([pid, page, wd.order, wd.text, *nb, *[round(v, 2) for v in b], wd.block, wd.line,
                            lab, _region(lab, b, ph, in_refs and wd.label == "references_block")])
                n += 1
    return n

# ---------------------------------------------------------------------------------------------- reading output
def _get(d: dict | None, *keys, default=None):
    if not isinstance(d, dict):
        return default
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return default


def find_output(facttagger_dir: str | Path) -> tuple[Path | None, Path | None]:
    d = Path(facttagger_dir)
    if not d.exists():
        return None, None
    facts = sorted(d.rglob("*_fact.json")) or sorted(d.rglob("fact.json"))
    ners = sorted(d.rglob("*_ner.json")) or sorted(d.rglob("ner.json"))
    return (facts[0] if facts else None), (ners[0] if ners else None)


def load(facttagger_dir: str | Path) -> dict | None:
    fact_p, ner_p = find_output(facttagger_dir)
    if not fact_p:
        return None
    warnings = []
    try:
        data = json.loads(fact_p.read_text(encoding="utf-8"))
    except Exception as e:
        return {"facts": [], "warnings": [f"Không đọc được {fact_p.name}: {e}"], "schema": None}
    facts = data if isinstance(data, list) else _get(data, "facts", "fact", "records", default=[])
    ner = {}
    if ner_p:
        try:
            nd = json.loads(ner_p.read_text(encoding="utf-8"))
            ents = nd if isinstance(nd, list) else _get(nd, "entities", "ents", default=[])
            ner = {str(_get(e, "entity_id", "id")): e for e in ents if isinstance(e, dict)}
        except Exception as e:
            warnings.append(f"Không đọc được {ner_p.name}: {e}")
    schema = _get(data, "schema", "schema_version") if isinstance(data, dict) else None
    if schema and not str(schema).startswith("pg-model2"):
        warnings.append(f"Schema FactTagger lạ: {schema} (vẫn đọc thử).")
    if not facts:
        warnings.append(f"{fact_p.name} không có fact nào.")
    return {"facts": facts, "ner": ner, "schema": schema, "producer": _get(data, "producer", "model", "version")
            if isinstance(data, dict) else None, "warnings": warnings, "path": str(fact_p)}


def _slot(fact: dict, name: str) -> dict | None:
    slots = _get(fact, "slots", "args", "arguments", default={}) or {}
    s = _get(slots, name, name.lower())
    if s is None:
        s = _get(fact, name.lower(), name)
    if isinstance(s, str):
        return {"text": s}
    if isinstance(s, list):
        s = s[0] if s else None
    return s if isinstance(s, dict) else None


def _pdf_box(item: dict, ner: dict, sizes: dict, page: int | None):
    ent = ner.get(str(_get(item, "entity_id", "value_id", "id")))
    b = _get(item, "bbox_pdf") or _get(ent, "bbox_pdf")
    if b:
        return list(map(float, b))
    b = _get(item, "bbox") or _get(ent, "bbox")
    if b and page in sizes:
        pw, ph = sizes[page]
        return [b[0] * pw / 1000, b[1] * ph / 1000, b[2] * pw / 1000, b[3] * ph / 1000]
    return None


def _word_at(words: dict[int, list[Word]], page: int, box) -> Word | None:
    if not box:
        return None
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    best, d = None, 1e9
    for w in words.get(page, []):
        if w.bbox[0] - 1 <= cx <= w.bbox[2] + 1 and w.bbox[1] - 1 <= cy <= w.bbox[3] + 1:
            return w
        dd = abs((w.bbox[0] + w.bbox[2]) / 2 - cx) + abs((w.bbox[1] + w.bbox[3]) / 2 - cy)
        if dd < d:
            best, d = w, dd
    return best if d < 15 else None


def to_claims(m2: dict, paper: dict, words, by_block, vocab):
    """FactTagger facts -> (result claims, setting claims, skipped, n_values)."""
    from .document import section_of_blocks

    sizes = {p["page"]: (p["width"], p["height"]) for p in paper["pages"]}
    secs = section_of_blocks(paper)
    ner = m2.get("ner", {})
    results, settings, skipped = [], [], Counter()
    n_values = 0
    for f in m2["facts"]:
        if not isinstance(f, dict):
            continue
        n_values += 1
        status = str(_get(f, "status", default="complete"))
        role = str(_get(f, "role", "value_role", default="absolute_result"))
        val = _get(f, "value", "VALUE", default={}) or {}
        if isinstance(val, str):
            val = {"text": val}
        vtext = _get(val, "text", "raw", "surface") or _get(f, "value_text", default="")
        page = int(_get(val, "page", default=_get(f, "page", default=0)) or 0)
        num = parse_number(str(vtext))
        if num is None:
            skipped["facttagger:not_a_number"] += 1
            continue
        box = _pdf_box(val, ner, sizes, page) or _pdf_box(f, ner, sizes, page)
        w = _word_at(words, page, box)
        if w is not None and w.label in ("table",):
            skipped["facttagger:table_value(dùng bảng theo luật)"] += 1
            continue
        if role in ("relative_change",):
            skipped["facttagger:relative_change"] += 1
            continue
        kind, title = secs.get(w.ir_block, ("other", "")) if w is not None and w.ir_block else ("other", "")
        loc = f.get("location") or {}
        if kind == "other" and loc.get("section"):
            title = loc["section"]
        if loc.get("record_kind") == "table":
            skipped["facttagger:table_value(dùng bảng theo luật)"] += 1
            continue
        if w is not None and w.label == "abstract_block":
            kind, title = "abstract", "Abstract"        # LNCS run-in "Abstract." heading (FactTagger misses it)
        if kind in ("related_work", "references"):
            skipped["facttagger:related_work"] += 1
            continue
        slots = {k: _slot(f, k) for k in ("MODEL", "DATASET", "METRIC", "SPLIT")}
        conf_vals = [float(_get(s, "conf", "score", default=1.0)) for s in slots.values() if s]
        role_conf = float(_get(f, "role_conf", "role_score", default=1.0))
        conf = min(conf_vals + [role_conf]) if conf_vals else role_conf
        evidence = _get(f, "evidence", "sentence", "context", default="") or ""
        if isinstance(evidence, dict):
            evidence = _get(evidence, "text", "sentence", default="")
        base = {"record_kind": "text", "source": "facttagger", "page": page, "bbox": box,
                "boxes": [(page, [round(v, 2) for v in box])] if box else [],
                "value_text": str(vtext), "_num": num, "percent_context": False,
                "section_kind": kind, "section_title": title, "evidence": str(evidence),
                "markers": {"bound": None, "aggregate": None}, "caveats": ["Fact từ FactTagger"],
                "fact_id": _get(f, "fact_id", "id"), "value_id": _get(f, "value_id", "entity_id"),
                "status": status, "needs_review": bool(_get(f, "needs_review", default=False)),
                "conf": round(conf, 3), "conditions": list(_get(f, "conditions", default=[]) or [])}
        m = slots["METRIC"]
        if role in ("hyperparameter",):
            if m and m.get("text"):
                sm = V.setting_mentions(m["text"])
                key = sm[0][2] if sm else V.norm(m["text"])
                c = dict(base, metric={"key": "setting:" + key, "text": m["text"], "how": "facttagger"}, model=None,
                         dataset=None, split=None, role="setting", dataset_multi=False)
                settings.append(c)
            continue
        if role not in ("absolute_result", "result"):
            skipped[f"facttagger:role:{role}"] += 1
            continue
        # same bar as the rule extractor: value + METRIC is enough to keep the fact; a missing MODEL is looked up in
        # the sentence (paper's model names, "our method"); a missing DATASET/SPLIT is left to the checker
        if status not in ("complete", "complete_inherited", "incomplete") or not (m and m.get("text")):
            skipped[f"facttagger:status:{status}" if status not in ("complete", "complete_inherited", "incomplete")
                    else "facttagger:no_metric"] += 1
            continue
        mm = vocab.metric_mentions((m.get("canonical") or m.get("text", ""))) if m else []
        mod, ds, sp = slots["MODEL"], slots["DATASET"], slots["SPLIT"]
        model_from_text = False
        if not mod:
            ev = str(evidence)
            pos = ev.find(str(vtext))
            cands = vocab.model_mentions(ev)
            if cands:
                pick = min(cands, key=lambda x: abs(x[0] - pos) if pos >= 0 else 0)
                mod = {"text": pick[3], "canonical": pick[3] if pick[2] != "__ours__" else "ours"}
                model_from_text = True
        mkey = V.norm(mod.get("canonical") or mod.get("text")) if mod else ""
        dm = vocab.dataset_mentions(ds.get("canonical") or ds.get("text", "")) if ds else []
        
        def slot_out(s, key, extra=None):
            if not s:
                return None
            spage = int(_get(s, "page", default=page) or page)
            return {"key": key, "text": s.get("text"), "how": "inherited" if _get(s, "source") == "inherited"
                    else "facttagger", "page": spage, "bbox": _pdf_box(s, ner, sizes, spage), "conf": _get(s, "conf"),
                    **(extra or {})}
        ours = vocab.is_ours(mkey) or bool(mod and V.OURS_LABEL_RE.search(mod.get("text", "")))
        c = dict(base)
        c.update({
            "metric": slot_out(m, mm[0][2] if mm else V.norm(m.get("text"))),
            "model": slot_out(mod, "__ours__" if ours else mkey, {"ours": ours, "named": mkey if not ours else None}),
            "dataset": slot_out(ds, dm[0][2] if dm else V.norm(ds.get("text"))) if ds else None,
            "split": slot_out(sp, (V.split_mentions(sp.get("text", "")) or [(0, 0, V.norm(sp.get("text")), "")])[0][2])
            if sp else None,
            "role": "absolute_result", "dataset_multi": False,
        })
        if status == "complete_inherited":
            c["caveats"] = c["caveats"] + ["Một phần thông tin kế thừa từ bảng/caption/mục"]
        if status == "incomplete":
            c["needs_review"] = True                       # never a Tier-A contradiction on its own
            c["caveats"] = c["caveats"] + ["FactTagger: fact chưa đủ slot"]
            if model_from_text:
                c["caveats"] = c["caveats"] + ["Mô hình lấy từ câu (FactTagger không gắn)"]
                c["model"]["how"] = "sentence"
        if c["model"] is None:
            skipped["facttagger:no_model(chỉ dùng cho số tổng hợp)"] += 1
        results.append(c)
    return results, settings, skipped, n_values
