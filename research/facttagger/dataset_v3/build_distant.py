"""Step 1 of FactTagger dataset v3: run PaperGuard (LayoutNet -> PaperIR -> Consistency rules) on every PDF and keep,
for each sentence value that EQUALS a table cell of the same paper (anchor verdict "match"), the words of the value and
of the row name / metric / dataset mentions in the same sentence.

Those agreements are distant supervision with a table as the teacher: no LLM, and the value, its method (row), metric
(column) and dataset (column group / caption) are read from the paper itself.

Usage: python build_distant.py <pdf_dir> <out_dir> [--limit N]
Writes <out_dir>/<paper_id>.json (one per paper) and skips papers already done (resumable).
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import sys
import time
import traceback
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[3] / "platform" / "backend"
sys.path.insert(0, str(BACKEND / "src"))

from paperguard.config import load_settings                      # noqa: E402
from paperguard.format_engine.core import load_template          # noqa: E402
from paperguard.ir.builder import build_paper_ir, paper_ir_to_json  # noqa: E402
from paperguard.parsing.document import parse_document           # noqa: E402
from paperguard.consistency import anchor                        # noqa: E402
import paperguard.consistency as C                               # noqa: E402

CAP = {}
_orig = anchor.anchor_claims


def _spy(tables, sents, agree):
    out = _orig(tables, sents, agree)
    CAP["tables"], CAP["sents"], CAP["out"] = tables, sents, out
    return out


anchor.anchor_claims = _spy


def _words_of(sent, s, e):
    """PDF words (page, bbox, text) covering sent.text[s:e]."""
    return [{"page": w.page, "bbox": [round(v, 2) for v in w.bbox], "text": w.text}
            for a, b, w in sent.spans if a < e and b > s]


def _find_tokens(sent_text, phrase):
    """Character span of the longest run of `phrase` words found in the sentence (case-insensitive), or None."""
    words = [w for w in re.findall(r"[A-Za-z0-9@+\-]+", phrase or "") if len(w) >= 2]
    if not words:
        return None
    for n in range(len(words), 0, -1):
        for i in range(0, len(words) - n + 1):
            pat = r"(?<![\w-])" + r"[\s\-/]*".join(re.escape(w) for w in words[i:i + n]) + r"(?![\w])"
            m = re.search(pat, sent_text, re.I)
            if m and (n > 1 or len(words[i]) >= 3 or words[i].isupper()):
                return m.span()
    return None


def harvest(paper_ir: dict, pdf: str) -> dict:
    CAP.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        rep = C.check_paper(paper_ir, pdf_path=pdf, source="rules")
    sents = list(CAP.get("sents") or [])
    facts, seen = [], set()
    for sp_ in rep.get("supported") or []:
        t, cell = sp_["text"], sp_["cell"]
        if t.get("record_kind") != "text" or not t.get("evidence_span") or not cell.get("table"):
            continue
        sent = next((s for s in sents if s.page == t["page"] and s.text.strip() == (t.get("evidence") or "").strip()), None)
        if sent is None:
            continue
        vs, ve = t["evidence_span"]
        key = (sent.page, sent.text, vs)
        if key in seen:
            continue
        seen.add(key)
        tb = cell["table"]
        slots = {}
        row = re.sub(r"\s*\[[\d,\s–-]+\]|\(ours\)|\(our\)", "", tb.get("row_label") or "", flags=re.I).strip()
        for typ, cands, src in (("MODEL", [t.get("model") or "", row], "row"),
                                ("METRIC", [tb.get("col_header", "").split(" / ")[-1], t.get("metric") or ""], "column"),
                                ("DATASET", [x for x in (tb.get("col_header", "").split(" / ")[:-1] + [tb.get("group") or ""]) if x]
                                 + ([t["dataset"]] if isinstance(t.get("dataset"), str) else []), "column_group")):
            for c in cands:
                sp = _find_tokens(sent.text, re.sub(r"[↑↓()%\[\]⋆∗*]", " ", c or ""))
                taken = [tuple(v["span"]) for v in slots.values()]
                if sp and not (sp[0] < ve and sp[1] > vs) and tuple(sp) not in taken:
                    slots[typ] = {"span": list(sp), "text": sent.text[sp[0]:sp[1]], "words": _words_of(sent, *sp),
                                  "canonical": c, "from": src}
                    break
        facts.append({
            "page": t["page"], "sentence": sent.text, "section_kind": sent.section_kind, "via": t.get("source"),
            "value": {"span": [vs, ve], "text": sent.text[vs:ve], "words": _words_of(sent, vs, ve)},
            "slots": slots,
            "table": {"label": tb.get("table_label"), "row_label": tb.get("row_label"), "col_header": tb.get("col_header"),
                      "group": tb.get("group"), "cell_text": cell.get("display"), "page": tb.get("page")},
        })
    return {"n_tables": len(CAP.get("tables") or []), "n_sentences": len(sents), "facts": facts,
            "summary": {k: (rep.get("summary") or {}).get(k) for k in ("n_claims_checked", "n_supported")}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    out = Path(a.out_dir)
    (out / "ir").mkdir(parents=True, exist_ok=True)
    cfg = load_settings()
    from paperguard.api.app import _make_engine
    engine = _make_engine(cfg)
    tpl_dir = Path(cfg["templates_dir"])
    tpl_dir = tpl_dir if tpl_dir.is_absolute() else BACKEND / tpl_dir
    pdfs = sorted(Path(a.pdf_dir).glob("*.pdf"))
    if a.limit:
        pdfs = pdfs[:a.limit]
    t0 = time.time()
    for k, pdf in enumerate(pdfs):
        pid = pdf.stem
        dst = out / f"{pid}.json"
        if dst.exists():
            continue
        try:
            doc = parse_document(str(pdf), None)
            layout = engine.predict(doc.pages, n_pages=doc.n_pages)
            ir = paper_ir_to_json(build_paper_ir(doc, layout, pdf.name))
            res = harvest(ir, str(pdf))
            res["paper_id"] = pid
            (out / "ir" / f"{pid}.json").write_text(json.dumps(ir, ensure_ascii=False), encoding="utf-8")
        except Exception as e:                      # one bad PDF must not stop the batch
            res = {"paper_id": pid, "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-1500:], "facts": []}
        dst.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        el = time.time() - t0
        print(f"[{k + 1}/{len(pdfs)}] {pid} facts={len(res['facts'])} {'ERR ' + res['error'] if res.get('error') else ''} "
              f"({el / (k + 1):.1f}s/paper)", flush=True)


if __name__ == "__main__":
    main()
