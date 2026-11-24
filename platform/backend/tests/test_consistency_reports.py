"""Consistency report caching must be independent from Memory configuration."""
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from paperguard.api.deps import STATE
from paperguard.api.routes.reports import router
from paperguard.consistency import SCHEMA
from paperguard.services.jobs import JobManager


@pytest.fixture
def manager(tmp_path):
    # Exercise real report methods without starting background model/reference workers.
    manager = JobManager.__new__(JobManager)
    manager.root = tmp_path
    manager.cons_cfg = {}
    manager.jobs = {"cached": {"id": "cached", "status": "done"}}
    # Intentionally no mem_cfg: Consistency must never read it.
    (tmp_path / "cached").mkdir()
    report = {"schema": SCHEMA, "available": True, "card": {}, "pairs": [], "findings": []}
    manager._save_consistency("cached", report)
    return manager


def test_cached_consistency_report_has_no_memory_dependency(manager):
    result = manager.consistency("cached")
    assert result["schema"] == SCHEMA and result["available"]


def test_consistency_endpoint_returns_cached_report(manager, monkeypatch):
    monkeypatch.setitem(STATE, "jobs", manager)
    app = FastAPI()
    app.include_router(router)
    response = TestClient(app).get("/api/jobs/cached/consistency")
    assert response.status_code == 200
    assert response.json()["schema"] == SCHEMA


def test_forced_rerun_uses_consistency_configuration(manager, monkeypatch):
    import paperguard.pipeline as pipeline
    manager.cons_cfg = {"enabled": True}
    monkeypatch.setattr(manager, "result", lambda jid: {"paper": {"blocks": []}, "format": {}})
    monkeypatch.setattr(manager, "_save", lambda job: None)
    called = []
    def run(paper, pdf, pages, output, cfg):
        called.append(cfg)
        return {"schema": SCHEMA, "available": True, "findings": []}
    monkeypatch.setattr(pipeline, "run_consistency", run)
    assert manager.consistency("cached", rerun=True)["available"]
    assert called == [manager.cons_cfg]


def test_unavailable_cache_is_retried_after_models_are_installed(manager, monkeypatch):
    import paperguard.pipeline as pipeline
    manager._save_consistency("cached", {"schema": SCHEMA, "available": False, "reason": "models not installed", "findings": []})
    monkeypatch.setattr(manager, "result", lambda jid: {"paper": {"blocks": []}, "format": {}})
    monkeypatch.setattr(manager, "_save", lambda job: None)
    monkeypatch.setattr(pipeline, "run_consistency", lambda *args: {"schema": SCHEMA, "available": True, "findings": []})
    assert manager.consistency("cached")["available"] is True
