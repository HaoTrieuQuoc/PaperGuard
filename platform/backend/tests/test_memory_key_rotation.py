import json

import httpx
import pytest

from paperguard.memory.explainer import (
    DEFAULT_GEMINI_MODEL, ExplanationServiceError, attach_rag_settings, chain_models, explain_match,
    explanation_key, provider_keys,
)

EVIDENCE = [{"evidence_id": "e1", "query_snippet": "This is a grounded source quotation.",
             "match_snippet": "This is another grounded source quotation."}]
VALID = {"summary": "Hai đoạn có ý chung.", "limitations": "Chỉ xét bằng chứng này.", "claims": [
    {"evidence_id": "e1", "explanation": "Điểm chung cần xem xét.",
     "query_quote": "a grounded source quotation", "match_quote": "another grounded source quotation"}]}
MATCH = {"paper_id": "p", "evidence": EVIDENCE}
GEMINI_OK = {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(VALID)}]}}]}
ROUTER_OK = {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(VALID)}}]}


class Client:
    """status_by_key: key -> HTTP status (default 200). Records which key each call used."""
    def __init__(self, status_by_key=None, headers=None, bad_output_keys=()):
        self.status_by_key, self.headers, self.bad = status_by_key or {}, headers or {}, set(bad_output_keys)
        self.keys = []

    def post(self, url, *, headers, **kwargs):
        key = headers.get("x-goog-api-key") or headers["Authorization"].removeprefix("Bearer ")
        self.keys.append(key)
        status = self.status_by_key.get(key, 200)
        request = httpx.Request("POST", url)
        if status != 200:
            return httpx.Response(status, request=request, headers=self.headers, json={"error": {"message": key}})
        if key in self.bad:
            return httpx.Response(200, request=request, json={"candidates": [{"finishReason": "STOP",
                                  "content": {"parts": [{"text": "not json"}]}}]})
        return httpx.Response(200, request=request, json=ROUTER_OK if "openrouter" in url else GEMINI_OK)


def test_keys_from_single_and_list_fields_are_merged_without_duplicates():
    cfg = {"gemini_api_key": "k1", "gemini_api_keys": "k2, k1 ,k3,"}
    assert provider_keys("gemini", cfg) == ["k1", "k2", "k3"]
    assert provider_keys("openrouter", cfg) == []


def test_chain_overrides_primary_and_fallback_and_drops_duplicates():
    cfg = {"llm_chain": "gemini:gemini-3.1-flash-lite, gemini:gemini-2.5-flash,openrouter:@preset/capstone,"
                        "gemini:gemini-3.1-flash-lite", "llm_fallback_provider": "openai"}
    assert chain_models(cfg) == [("gemini", "gemini-3.1-flash-lite"), ("gemini", "gemini-2.5-flash"),
                                 ("openrouter", "@preset/capstone")]
    legacy = {"llm_fallback_provider": "gemini", "llm_fallback_model": "gemini-2.5-flash"}
    assert chain_models(legacy) == [("gemini", DEFAULT_GEMINI_MODEL), ("gemini", "gemini-2.5-flash")]


def test_keys_rotate_round_robin():
    cfg = {"gemini_api_keys": "k1,k2,k3"}
    c = Client()
    for _ in range(4):
        explain_match(MATCH, cfg, client=c)
    assert c.keys == ["k1", "k2", "k3", "k1"]


def test_quota_hit_moves_to_next_key_and_cools_down_the_exhausted_one():
    cfg = {"gemini_api_keys": "k1,k2"}
    c = Client({"k1": 429}, headers={"Retry-After": "120"})
    assert explain_match(MATCH, cfg, client=c)["provider"] == "gemini"
    assert c.keys == ["k1", "k2"]
    c.keys.clear()
    for _ in range(3):  # k1 is skipped while cooling down, even when rotation would pick it first
        explain_match(MATCH, cfg, client=c)
    assert c.keys == ["k2", "k2", "k2"]


def test_rejected_key_is_disabled_and_never_retried():
    cfg = {"gemini_api_keys": "bad,good"}
    c = Client({"bad": 401})
    explain_match(MATCH, cfg, client=c)
    for _ in range(3):
        explain_match(MATCH, cfg, client=c)
    assert c.keys.count("bad") == 1


def test_bad_output_tries_next_slot_without_cooling_down_the_key():
    cfg = {"gemini_api_keys": "k1,k2"}
    c = Client(bad_output_keys={"k1"})
    explain_match(MATCH, cfg, client=c)
    assert c.keys == ["k1", "k2"]
    report = {"matches": [], "local_alerts": []}
    attach_rag_settings(report, cfg)
    assert report["rag"]["chain"][0]["ready"] == 2


def test_transient_error_fails_over_without_retrying_when_another_slot_exists(monkeypatch):
    monkeypatch.setattr("paperguard.memory.explainer.time.sleep", lambda _: pytest.fail("must not sleep"))
    cfg = {"gemini_api_key": "g", "llm_fallback_provider": "openrouter",
           "llm_fallback_model": "@preset/capstone", "openrouter_api_key": "r"}
    c = Client({"g": 503})
    assert explain_match(MATCH, cfg, client=c)["provider"] == "openrouter"
    assert c.keys == ["g", "r"]


def test_all_keys_cooling_down_fails_fast_with_retry_after():
    cfg = {"gemini_api_keys": "k1,k2"}
    c = Client({"k1": 429, "k2": 429}, headers={"Retry-After": "90"})
    with pytest.raises(ExplanationServiceError):
        explain_match(MATCH, cfg, client=c)
    calls = len(c.keys)
    with pytest.raises(ExplanationServiceError) as caught:
        explain_match(MATCH, cfg, client=c)
    assert len(c.keys) == calls  # no upstream call while every key is cooling down
    assert caught.value.status_code == 429 and 1 <= caught.value.retry_after <= 90
    assert "k1" not in str(caught.value) and "k2" not in str(caught.value)


def test_all_keys_rejected_reports_configuration_problem():
    cfg = {"gemini_api_keys": "k1"}
    c = Client({"k1": 403})
    with pytest.raises(RuntimeError):
        explain_match(MATCH, cfg, client=c)
    with pytest.raises(RuntimeError, match="401/403"):
        explain_match(MATCH, cfg, client=c)
    assert len(c.keys) == 1


def test_rag_settings_report_chain_health_without_keys():
    cfg = {"gemini_api_keys": "secret-a,secret-b", "llm_fallback_provider": "openrouter",
           "llm_fallback_model": "@preset/capstone"}
    explain_match(MATCH, cfg, client=Client({"secret-a": 429}))
    report = {"matches": [], "local_alerts": []}
    attach_rag_settings(report, cfg)
    rag = report["rag"]
    assert rag["enabled"] and rag["fallback_provider"] == "openrouter"
    assert rag["chain"] == [{"provider": "gemini", "model": DEFAULT_GEMINI_MODEL, "keys": 2, "ready": 1},
                            {"provider": "openrouter", "model": "@preset/capstone", "keys": 0, "ready": 0}]
    assert "secret" not in json.dumps(rag)

