"""Regression contracts for semantic gating, grounding, and persistent index recovery."""
import json
import numpy as np
import pytest

from paperguard.memory.chunker import chunk_paper_ir
from paperguard.memory.matcher import query_paper
from paperguard.memory.store import MemoryStore
from paperguard.memory.explainer import explain_match, validate_explanation
from paperguard.memory import config_fingerprint


TEXT = " ".join(f"word{i}" for i in range(80))


def paper(text=TEXT):
    return {"blocks": [{"label": "body_text", "page": 2, "bbox": [1, 2, 3, 4], "text": text}]}


class Embedder:
    model_name = "fixture"
    def encode(self, texts):
        return np.tile(np.array([1., 0.], dtype=np.float32), (len(texts), 1))


class Verifier:
    model_name = "fixture-sts"
    def __init__(self, score):
        self.score = score
    def predict(self, pairs):
        return [self.score] * len(pairs)


@pytest.fixture
def store(tmp_path):
    s = MemoryStore(tmp_path / "memory", dim=2)
    ch = chunk_paper_ir(paper())
    s.upsert_paper({"paper_id": "source", "title": "Source", "sha256": "same"}, ch, Embedder().encode(ch))
    yield s
    s.close()


def test_strict_thresholds_require_semantic_over_75_or_lexical_over_40(store):
    # Semantic <= 0.75 and lexical <= 0.40 -> NOT flagged
    other_words = " ".join(f"alternative{i}" for i in range(80))
    rep = query_paper(paper(other_words), store, Embedder(), verifier=Verifier(.75))
    assert rep["matches"] == rep["local_alerts"] == rep["related"] == []
    assert rep["pipeline"]["verified_pairs"] == 1
    # Lexical > 0.40 (exact copy) IS flagged even when semantic <= 0.75
    rep_lex = query_paper(paper(), store, Embedder(), verifier=Verifier(.30))
    assert len(rep_lex["matches"]) == 1 and rep_lex["matches"][0]["evidence"][0]["kind"] == "exact"


def test_paraphrase_can_pass_without_lexical_overlap(store):
    other_words = " ".join(f"alternative{i}" for i in range(80))
    rep = query_paper(paper(other_words), store, Embedder(), verifier=Verifier(.92))
    e = rep["matches"][0]["evidence"][0]
    assert e["lexical"] == 0 and e["kind"] == "paraphrase"
    assert rep["matches"][0]["similarity_pct"] == 100


def test_multiple_source_chunks_are_reranked_before_selecting_best(store):
    ch = chunk_paper_ir(paper())
    ch.append({**ch[0], "chunk_idx": 1, "text": "second candidate " * 40})
    store.upsert_paper({"paper_id": "source", "title": "Source"}, ch, Embedder().encode(ch))
    class PreferSecond:
        model_name = "fixture"
        def predict(self, pairs):
            return [.99 if b.startswith("second candidate") else .1 for a, b in pairs]
    rep = query_paper(paper(), store, Embedder(), verifier=PreferSecond())
    assert rep["matches"][0]["evidence"][0]["match_snippet"].startswith("second candidate")


def test_identical_other_job_detected_but_own_job_excluded(store):
    rep = query_paper(paper(), store, Embedder(), verifier=Verifier(.99), sha256="same", paper_id="other")
    assert rep["matches"][0]["paper_id"] == "source"
    assert not rep["in_memory"]
    own = query_paper(paper(), store, Embedder(), verifier=Verifier(.99), paper_id="source")
    assert own["in_memory"] and not own["matches"]


def test_no_text_and_empty_corpus_are_explicit(tmp_path):
    with_store = MemoryStore(tmp_path / "empty", dim=2)
    try:
        rep = query_paper({}, with_store, Embedder(), verifier=Verifier(.99))
        assert rep["query_chunks"] == 0 and len(rep["warnings"]) == 2
    finally:
        with_store.close()


def test_nonoverlapping_chunks_preserve_all_words_and_pages():
    long = " ".join(f"unique{i}" for i in range(421))
    ir = paper(long)
    ir["blocks"].append({"label": "body_text", "page": 3, "bbox": [5, 6, 7, 8], "text": TEXT})
    chunks = chunk_paper_ir(ir)
    assert sum(c["n_words"] for c in chunks) == 501
    assert " ".join(c["text"] for c in chunks[:-1]) == long
    assert chunks[-1]["page"] == 3 and chunks[-1]["bbox"] == [5, 6, 7, 8]


def test_revision_changes_even_when_paper_counts_stay_constant(store):
    old = store.stats()["revision"]
    ch = chunk_paper_ir(paper())
    store.upsert_paper({"paper_id": "source", "title": "Updated"}, ch, Embedder().encode(ch))
    assert store.stats()["revision"] != old
    assert store.stats()["papers"] == 1


def test_failed_vector_write_recovers_after_restart(store, monkeypatch):
    root = store.root
    old = store._qdrant.upsert
    def failure(**kwargs):
        raise RuntimeError("network interrupted")
    monkeypatch.setattr(store._qdrant, "upsert", failure)
    ch = chunk_paper_ir(paper())
    with pytest.raises(RuntimeError):
        store.upsert_paper({"paper_id": "new", "title": "New"}, ch, Embedder().encode(ch))
    assert store._conn.execute("SELECT COUNT(*) FROM vector_outbox").fetchone()[0] == 1
    monkeypatch.setattr(store._qdrant, "upsert", old)
    # Flush via public search after failure (same recovery executed at restart).
    assert len(store.search_batch(Embedder().encode([TEXT]))[0]) == 2
    assert store._conn.execute("SELECT COUNT(*) FROM vector_outbox").fetchone()[0] == 0
    assert store.stats()["papers"] == 2


def test_invalid_vectors_do_not_modify_corpus(store):
    revision = store.stats()["revision"]
    with pytest.raises(ValueError):
        store.upsert_paper({"paper_id": "bad"}, chunk_paper_ir(paper()), np.array([[np.nan, 0]]))
    assert store.stats()["revision"] == revision


@pytest.mark.parametrize("score", [float("nan"), 1.1, -.1])
def test_invalid_verifier_output_fails_closed(store, score):
    with pytest.raises(ValueError):
        query_paper(paper(), store, Embedder(), verifier=Verifier(score))


def test_config_fingerprint_changes_without_exposing_secrets():
    assert config_fingerprint({"semantic_threshold": .8}) != config_fingerprint({"semantic_threshold": .9})
    assert config_fingerprint({"llm_api_key": "secret"}) == config_fingerprint({})


EVIDENCE = [{"evidence_id": "e1", "query_snippet": "This is a grounded source quotation.",
             "match_snippet": "This is another grounded source quotation."}]
VALID = {"summary": "Hai đoạn có ý chung.", "limitations": "Chỉ xét bằng chứng này.", "claims": [
    {"evidence_id": "e1", "explanation": "Điểm chung cần xem xét.",
     "query_quote": "a grounded source quotation", "match_quote": "another grounded source quotation"}]}


def test_rag_rejects_fabricated_citations():
    assert validate_explanation(VALID, EVIDENCE) == VALID
    bad = json.loads(json.dumps(VALID))
    bad["claims"][0]["evidence_id"] = "invented"
    with pytest.raises(ValueError):
        validate_explanation(bad, EVIDENCE)
    bad["claims"][0]["evidence_id"] = "e1"
    bad["claims"][0]["query_quote"] = "This quote was invented by a language model"
    with pytest.raises(ValueError):
        validate_explanation(bad, EVIDENCE)


def test_rag_request_is_bounded_and_never_persists_provider_key():
    class Client:
        def post(self, url, **kwargs):
            assert url == "https://api.openai.com/v1/chat/completions"
            assert kwargs["json"]["store"] is False
            assert kwargs["json"]["response_format"]["json_schema"]["strict"]
            assert kwargs["timeout"] == 45
            import httpx
            return httpx.Response(200, request=httpx.Request("POST", url), json={"choices": [
                {"finish_reason": "stop", "message": {"content": json.dumps(VALID)}}]})
    result = explain_match({"paper_id": "p", "evidence": EVIDENCE}, {"llm_provider": "openai", "llm_api_key": "secret"}, client=Client())
    assert result["claims"] and "secret" not in json.dumps(result)


def test_rag_missing_key_does_not_send_request():
    with pytest.raises(ValueError, match="API_KEY"):
        explain_match({"paper_id": "p", "evidence": EVIDENCE}, {})


def test_outbox_is_replayed_on_restart(tmp_path, monkeypatch):
    root = tmp_path / "restart"
    original = MemoryStore(root, dim=2)
    def interrupted(**kwargs):
        raise RuntimeError("interrupted")
    monkeypatch.setattr(original._qdrant, "upsert", interrupted)
    ch = chunk_paper_ir(paper())
    with pytest.raises(RuntimeError):
        original.upsert_paper({"paper_id": "p", "title": "P"}, ch, Embedder().encode(ch))
    original.close()
    recovered = MemoryStore(root, dim=2)
    try:
        assert recovered.stats()["papers"] == 1
        assert recovered.search_batch(Embedder().encode([TEXT]))[0][0]["paper_id"] == "p"
        assert recovered._conn.execute("SELECT COUNT(*) FROM vector_outbox").fetchone()[0] == 0
    finally:
        recovered.close()


def test_model_identity_change_is_rejected_and_does_not_lock_store(tmp_path):
    root = tmp_path / "identity"
    MemoryStore(root, dim=2).close()
    with pytest.raises(ValueError, match="Embedding model changed"):
        MemoryStore(root, dim=3)
    MemoryStore(root, dim=2).close()


def test_token_budget_respects_both_tokenizers_without_losing_words():
    import re
    class Tokenizer:
        def __init__(self, width):
            self.width = width
        def __call__(self, text, **kwargs):
            offsets = []
            for m in re.finditer(r"\S+", text):
                offsets.extend((i, min(m.end(), i + self.width)) for i in range(m.start(), m.end(), self.width))
            return {"offset_mapping": offsets}
    tokenizers = (Tokenizer(3), Tokenizer(2))
    text = " ".join(f"longword{i}" for i in range(190))
    ch = chunk_paper_ir(paper(text), tokenizer=tokenizers)
    assert " ".join(c["text"] for c in ch) == text
    assert sum(c["n_words"] for c in ch) == 190
    assert all(len(t(c["text"])["offset_mapping"]) <= 220 for c in ch for t in tokenizers)


def test_batched_numpy_search_matches_single_query(store):
    query = Embedder().encode([TEXT] * 40)
    results = store.search_batch(query)
    assert len(results) == 40
    assert all(row[0]["paper_id"] == "source" for row in results)
