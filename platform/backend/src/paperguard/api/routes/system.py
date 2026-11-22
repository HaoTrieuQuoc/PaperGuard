"""Health, templates, rule catalogue, and raw LayoutNet inference for another instance (/v1/layout)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from ...consistency import fields
from ...format_engine.core import CATEGORIES, RULES
from ..deps import STATE

router = APIRouter()


@router.get("/api/health")
def health():
    eng = STATE.get("engine")
    return {"status": "ok", "engine": eng.info if eng else None, "templates": list(STATE.get("templates", {})),
            "parse_workers": STATE["cfg"].get("parsing", {}).get("workers"),
            "consistency_models": fields.engine_status()}


@router.get("/api/templates")
def templates():
    return [{"id": k, **{f: t.get(f) for f in ("template_id", "name", "version", "description")},
             "page_limit": (t.get("rules", {}).get("F-PAGE-07") or {}).get("max_pages")}
            for k, t in STATE["templates"].items()]


@router.get("/api/rules")
def rules():
    from ...format_engine import rules as _  # noqa: F401  (register)

    return {"categories": CATEGORIES,
            "rules": [{"id": r.id, "category": r.category, "title": r.title, "description": r.description,
                       "reference": r.reference, "severity": r.severity} for r in RULES.values()]}


@router.post("/v1/layout")
def layout_infer(payload: dict):
    """Inference-only endpoint used by RemoteLayoutEngine."""
    from ...layout.engine import decode_remote_pages

    eng = STATE["engine"]
    if eng.info.get("backend") != "local":
        raise HTTPException(400, "Instance này không giữ model.")
    res = eng.predict(decode_remote_pages(payload["pages"]), n_pages=payload.get("n_pages"))
    for p in res["pages"]:
        p["label_probs"] = p["label_probs"].round(4).tolist()
        p["block_probs"] = {str(k): v.round(4).tolist() for k, v in p["block_probs"].items()}
    return JSONResponse(res)
