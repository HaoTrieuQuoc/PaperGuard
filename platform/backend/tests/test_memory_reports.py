import threading

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import paperguard.memory as memory
from paperguard.api.deps import STATE
from paperguard.api.routes.reports import router
from paperguard.services.memory import MemoryJobsMixin


class Manager(MemoryJobsMixin):
    def __init__(self, root):
        self.root = root
        self.mem_cfg = {"semantic_threshold": .8}
        self.lock = threading.Lock()
        self.memory_locks = {}
        self.jobs = {"j": {"id": "j", "status": "done"}}
        (root / "j").mkdir()

    def result(self, jid):
        return {"paper": {"blocks": []}}

    def _save(self, job):
        pass

    def get(self, jid):
        return self.jobs.get(jid)


@pytest.fixture
def manager(tmp_path, monkeypatch):
    m = Manager(tmp_path)
    class Store:
        revision = "r1"
        def stats(self):
            return {"revision": self.revision, "papers": 2, "chunks": 3}
        def has_paper(self, **kwargs):
            return None
    store = Store()
    calls = []
    def check(*args, **kwargs):
        calls.append(1)
        return {"schema": memory.SCHEMA, "available": True, "in_memory": False,
                "config_fingerprint": memory.config_fingerprint(m.mem_cfg), "corpus": store.stats(),
                "matches": [], "local_alerts": [], "related": [], "query_chunks": 1}
    monkeypatch.setattr(memory, "get_store", lambda *a: store)
    monkeypatch.setattr(memory, "check_paper_memory", check)
    return m, store, calls


def test_reports_invalidate_on_revision_config_and_corruption(manager):
    m, store, calls = manager
    m.memory("j")
    m.memory("j")
    assert len(calls) == 1
    store.revision = "r2"
    m.memory("j")
    assert len(calls) == 2
    m.mem_cfg["semantic_threshold"] = .9
    m.memory("j")
    assert len(calls) == 3
    (m.root / "j" / "memory.json").write_text("{broken")
    m.memory("j")
    assert len(calls) == 4
    assert not list((m.root / "j").glob("*.tmp"))


def test_rag_cache_avoids_repeat_api_calls(manager, monkeypatch):
    from paperguard.memory import explainer
    m, store, calls = manager
    rep = m.memory("j")
    rep["matches"] = [{"paper_id": "p", "evidence": [{"evidence_id": "e", "query_snippet": "Source query text", "match_snippet": "Matching text"}]}]
    m._save_memory("j", rep)
    generated = []
    def explain(match, cfg):
        generated.append(1)
        return {"cache_key": explainer.explanation_key(match, explainer.DEFAULT_GEMINI_MODEL), "summary": "Grounded"}
    monkeypatch.setattr(explainer, "explain_match", explain)
    assert m.explain_memory("j", "p", "e")["summary"] == "Grounded"
    m.explain_memory("j", "p", "e")
    assert len(generated) == 1
    with pytest.raises(ValueError):
        m.explain_memory("j", "unknown", "e")
    with pytest.raises(ValueError):
        m.explain_memory("j", "p", "not-owned-by-this-match")


def test_explanation_from_fallback_provider_is_served_from_cache(manager, monkeypatch):
    from paperguard.memory import explainer
    m, store, calls = manager
    m.mem_cfg.update(gemini_api_key="g", llm_fallback_provider="openrouter",
                     llm_fallback_model="@preset/capstone", openrouter_api_key="r")
    rep = m.memory("j")
    rep["matches"] = [{"paper_id": "p", "evidence": [{"evidence_id": "e", "query_snippet": "Source query text", "match_snippet": "Matching text"}]}]
    m._save_memory("j", rep)
    generated = []
    def explain(match, cfg):
        generated.append(1)
        return {"cache_key": explainer.explanation_key(match, "@preset/capstone", "openrouter"), "summary": "From fallback"}
    monkeypatch.setattr(explainer, "explain_match", explain)
    assert m.explain_memory("j", "p", "e")["summary"] == "From fallback"
    assert m.explain_memory("j", "p", "e")["summary"] == "From fallback"
    assert len(generated) == 1

def test_explanations_are_cached_independently_per_evidence(manager, monkeypatch):
    from paperguard.memory import explainer
    m, _, _ = manager
    rep = m.memory("j")
    evidence = [{"evidence_id": eid, "query_snippet": "Query passage " + eid,
                 "match_snippet": "Source passage " + eid} for eid in ("e1", "e2")]
    rep["matches"] = [{"paper_id": "p", "evidence": evidence}]
    m._save_memory("j", rep)
    calls = []
    def explain(match, cfg):
        assert len(match["evidence"]) == 1
        calls.append(match["evidence"][0]["evidence_id"])
        return {"cache_key": explainer.explanation_key(match, explainer.DEFAULT_GEMINI_MODEL), "summary": calls[-1]}
    monkeypatch.setattr(explainer, "explain_match", explain)
    for eid in ("e1", "e2", "e1", "e2"):
        assert m.explain_memory("j", "p", eid)["summary"] == eid
    assert calls == ["e1", "e2"]


def test_memory_routes_validate_and_report_failures(manager, monkeypatch):
    m, _, _ = manager
    monkeypatch.setitem(STATE, "jobs", m)
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    response = client.get("/api/jobs/j/memory")
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert client.get("/api/jobs/missing/memory").status_code == 404
    assert client.post("/api/jobs/j/memory/explain", json={"paper_id": ""}).status_code == 422
    assert client.post("/api/jobs/j/memory/explain", json={"paper_id": "unknown", "evidence_id": "e"}).status_code == 400
    def failed(*args):
        raise RuntimeError("Provider unavailable")
    monkeypatch.setattr(m, "explain_memory", failed)
    assert client.post("/api/jobs/j/memory/explain", json={"paper_id": "p", "evidence_id": "e"}).status_code == 502
    m.jobs["j"]["status"] = "running"
    assert client.get("/api/jobs/j/memory").status_code == 409


def test_export_uses_semantic_labels_and_empty_corpus_is_inconclusive():
    from paperguard.services.export import COLUMNS, row
    job = {"file_name": "a.pdf", "status": "done", "created_at": "2026-11-24T10:00:00",
           "memory": {"available": True, "matches": 0, "local_alerts": 1,
                      "top_semantic": 92, "corpus_papers": 2, "query_chunks": 3}}
    value = dict(zip(COLUMNS, row(1, job, {"format": {}}, None)))["Paper Memory"]
    assert "AI 92/100" in value
    job["memory"].update(local_alerts=0, corpus_papers=0)
    value = dict(zip(COLUMNS, row(1, job, {"format": {}}, None)))["Paper Memory"]
    assert value == "Chưa đủ dữ liệu đối chiếu"


def test_source_pdf_is_linked_only_when_original_job_and_file_exist(manager):
    m, _, _ = manager
    m.jobs["source"] = {"id": "source", "status": "done"}
    source_dir = m.root / "source"
    source_dir.mkdir()
    pdf = source_dir / "input.pdf"
    pdf.write_bytes(b"%PDF-test")
    report = {"matches": [{"paper_id": "p", "job_id": "source"}], "local_alerts": []}
    assert m._memory_sources(report)["matches"][0]["source_pdf_available"] is True
    pdf.unlink()
    assert m._memory_sources(report)["matches"][0]["source_pdf_available"] is False


def test_source_links_do_not_claim_external_corpus_pdf_is_local(manager):
    m, _, _ = manager
    report = {"matches": [{"paper_id": "lncs", "source_url": "https://doi.org/example", "job_id": None}],
              "local_alerts": [{"paper_id": "deleted", "job_id": "missing"}]}
    m._memory_sources(report)
    assert not report["matches"][0]["source_pdf_available"]
    assert report["matches"][0]["source_url"] == "https://doi.org/example"
    assert not report["local_alerts"][0]["source_pdf_available"]


def test_llm_failure_returns_labeled_local_evidence_without_poisoning_cache(manager, monkeypatch):
    from paperguard.memory import explainer
    m, _, _ = manager
    rep=m.memory("j")
    rep["matches"]=[{"paper_id":"p","evidence":[{"evidence_id":"e","query_snippet":"This original query passage is available for inspection.","match_snippet":"This original source passage is available for inspection."}]}]
    m._save_memory("j",rep)
    attempts=[]
    def failed(*args):
        attempts.append(1)
        raise RuntimeError("AI could not produce a valid citation")
    monkeypatch.setattr(explainer,"explain_match",failed)
    for _ in range(2):
        result=m.explain_memory("j","p","e")
        assert result["mode"]=="evidence_fallback" and result["provider"]=="local"
        assert result["cache_key"]=="" and result["warning"]
        assert result["claims"][0]["query_quote"] in rep["matches"][0]["evidence"][0]["query_snippet"]
    assert len(attempts)==2
    assert "explanation" not in m.memory("j")["matches"][0]["evidence"][0]
    def success(match,cfg):
        return {"mode":"llm","summary":"Recovered", "cache_key":explainer.explanation_key(match,explainer.DEFAULT_GEMINI_MODEL)}
    monkeypatch.setattr(explainer,"explain_match",success)
    assert m.explain_memory("j","p","e")["summary"]=="Recovered"
    assert m.memory("j")["matches"][0]["evidence"][0]["explanation"]["mode"]=="llm"
