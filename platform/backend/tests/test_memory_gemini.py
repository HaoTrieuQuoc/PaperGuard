import json

import httpx
import pytest

from paperguard.memory.explainer import (
    DEFAULT_GEMINI_MODEL, attach_rag_settings, explain_match, explanation_key, provider_config,
)

EVIDENCE = [{"evidence_id": "e1", "query_snippet": "This is a grounded source quotation.",
             "match_snippet": "This is another grounded source quotation."}]
VALID = {"summary": "Hai đoạn có ý chung.", "limitations": "Chỉ xét bằng chứng này.", "claims": [
    {"evidence_id": "e1", "explanation": "Điểm chung cần xem xét.",
     "query_quote": "a grounded source quotation", "match_quote": "another grounded source quotation"}]}
MATCH = {"paper_id": "p", "evidence": EVIDENCE}


class Client:
    def __init__(self, status=200, finish="STOP", body=None):
        self.status, self.finish, self.body = status, finish, body
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        body = self.body if self.body is not None else {"candidates": [{"finishReason": self.finish,
            "content": {"parts": [{"thought": True, "text": "internal text must be excluded"},
                                  {"text": json.dumps(VALID)}]}}]}
        return httpx.Response(self.status, request=httpx.Request("POST", url), json=body)


def test_gemini_request_uses_native_json_schema_and_key_header():
    c = Client()
    result = explain_match(MATCH, {"gemini_api_key": "google-secret"}, client=c)
    url, args = c.calls[0]
    assert url == f"https://generativelanguage.googleapis.com/v1beta/models/{DEFAULT_GEMINI_MODEL}:generateContent"
    assert "google-secret" not in url
    assert args["headers"] == {"x-goog-api-key": "google-secret"}
    config = args["json"]["generationConfig"]
    assert config["responseMimeType"] == "application/json"
    assert config["responseJsonSchema"]["additionalProperties"] is False
    assert config["maxOutputTokens"] == 3072 and args["timeout"] == 60
    assert result["provider"] == "gemini" and result["claims"]
    assert "google-secret" not in json.dumps(result)


def test_keys_are_never_shared_between_providers():
    c = Client()
    with pytest.raises(ValueError, match="PAPERGUARD_GEMINI_API_KEY"):
        explain_match(MATCH, {"llm_api_key": "openai-secret"}, client=c)
    with pytest.raises(ValueError, match="PAPERGUARD_MEMORY_LLM_API_KEY"):
        explain_match(MATCH, {"llm_provider": "openai", "gemini_api_key": "google-secret"}, client=c)
    assert not c.calls


@pytest.mark.parametrize("status", [400, 401, 403, 404, 429, 500])
def test_api_errors_are_sanitized_without_retry_or_fallback(status):
    c = Client(status=status, body={"error": {"message": "google-secret must not be exposed"}})
    with pytest.raises(RuntimeError) as exc:
        explain_match(MATCH, {"gemini_api_key": "google-secret"}, client=c)
    assert "google-secret" not in str(exc.value)
    if status == 429:
        assert "hạn mức" in str(exc.value)
    assert len(c.calls) == 1


@pytest.mark.parametrize("finish", ["MAX_TOKENS", "SAFETY", "RECITATION"])
def test_incomplete_or_blocked_gemini_output_is_rejected(finish):
    with pytest.raises(RuntimeError):
        explain_match(MATCH, {"gemini_api_key": "secret"}, client=Client(finish=finish))


def test_fabricated_gemini_quotes_are_rejected():
    data = json.loads(json.dumps(VALID))
    data["claims"][0]["query_quote"] = "This quotation is not in the source"
    c = Client(body={"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(data)}]}}]})
    with pytest.raises(RuntimeError):
        explain_match(MATCH, {"gemini_api_key": "secret"}, client=c)


def test_provider_and_model_changes_invalidate_only_rag_cache():
    match = {**MATCH, "explanation": {"cache_key": explanation_key(MATCH, DEFAULT_GEMINI_MODEL, "gemini")}}
    report = {"matches": [match], "local_alerts": []}
    attach_rag_settings(report, {"gemini_api_key": "secret"})
    assert report["rag"]["enabled"] and "explanation" in match
    attach_rag_settings(report, {"llm_provider": "openai"})
    assert not report["rag"]["enabled"] and "explanation" not in match
    assert match["evidence"] == EVIDENCE
    assert explanation_key(MATCH, "same-name", "gemini") != explanation_key(MATCH, "same-name", "openai")


@pytest.mark.parametrize("cfg", [{"llm_provider": "unknown"}, {"llm_model": "bad/model?key=secret"}])
def test_invalid_provider_or_model_is_rejected_before_request(cfg):
    with pytest.raises(ValueError):
        provider_config(cfg)


def test_gemini_environment_variables_are_loaded(monkeypatch):
    from paperguard import config
    monkeypatch.setattr(config, "load_dotenv", lambda: None)
    monkeypatch.setenv("PAPERGUARD_MEMORY_LLM_PROVIDER", "gemini")
    monkeypatch.setenv("PAPERGUARD_GEMINI_API_KEY", "fixture-key")
    monkeypatch.setenv("PAPERGUARD_MEMORY_LLM_MODEL", DEFAULT_GEMINI_MODEL)
    provider, model, key = provider_config(config.load_settings()["memory"])
    assert (provider, model, key) == ("gemini", DEFAULT_GEMINI_MODEL, "fixture-key")


def test_google_high_demand_is_reported_as_service_unavailable(monkeypatch):
    monkeypatch.setattr("paperguard.memory.explainer.time.sleep", lambda _: None)
    from paperguard.memory.explainer import ExplanationServiceError
    client = Client(status=503, body={"error": {"code": 503, "status": "UNAVAILABLE",
                    "message": "This model is currently experiencing high demand."}})
    with pytest.raises(ExplanationServiceError) as caught:
        explain_match(MATCH, {"gemini_api_key": "secret"}, client=client)
    assert caught.value.status_code == 503
    assert caught.value.retry_after == 30
    assert "quá tải" in str(caught.value)
    assert len(client.calls) == 3


def test_explanation_route_preserves_busy_status_and_retry_after(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from paperguard.api.deps import STATE
    from paperguard.api.routes.reports import router
    from paperguard.memory.explainer import ExplanationServiceError
    class Manager:
        def get(self, jid):
            return {"status": "done"}
        def explain_memory(self, *args):
            raise ExplanationServiceError("Gemini đang quá tải", 503, retry_after=30)
    monkeypatch.setitem(STATE, "jobs", Manager())
    app = FastAPI()
    app.include_router(router)
    response = TestClient(app).post("/api/jobs/j/memory/explain", json={"paper_id": "p", "evidence_id": "e"})
    assert response.status_code == 503
    assert response.headers["retry-after"] == "30"
    assert response.json()["detail"] == "Gemini đang quá tải"


def test_gemini_primary_falls_back_to_openrouter_when_unavailable():
    class DualClient:
        def __init__(self, gemini_status=429):
            self.gemini_status = gemini_status
            self.calls = []

        def post(self, url, **kwargs):
            self.calls.append((url, kwargs))
            if "generativelanguage.googleapis.com" in url:
                return httpx.Response(self.gemini_status, request=httpx.Request("POST", url), json={"error": {"message": "quota"}})
            return httpx.Response(200, request=httpx.Request("POST", url),
                                  json={"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(VALID)}}]})

    cfg = {
        "llm_provider": "gemini",
        "llm_model": DEFAULT_GEMINI_MODEL,
        "gemini_api_key": "google-secret",
        "llm_fallback_provider": "openrouter",
        "llm_fallback_model": "@preset/capstone",
        "openrouter_api_key": "router-secret",
    }
    client = DualClient(gemini_status=429)
    res = explain_match(MATCH, cfg, client=client)
    assert res["provider"] == "openrouter" and res["model"] == "@preset/capstone"
    assert len(client.calls) == 2
    assert client.calls[0][1]["headers"] == {"x-goog-api-key": "google-secret"}
    assert client.calls[1][1]["headers"] == {"Authorization": "Bearer router-secret"}

    # Missing Gemini key with configured OpenRouter fallback uses OpenRouter directly
    client2 = DualClient()
    cfg_no_gem = {**cfg, "gemini_api_key": ""}
    report = {"matches": [dict(MATCH)], "local_alerts": []}
    attach_rag_settings(report, cfg_no_gem)
    assert report["rag"]["enabled"] is True and report["rag"]["fallback_provider"] == "openrouter"
    res2 = explain_match(MATCH, cfg_no_gem, client=client2)
    assert res2["provider"] == "openrouter" and len(client2.calls) == 1
