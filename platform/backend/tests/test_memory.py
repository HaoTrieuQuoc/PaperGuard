"""Unit tests for Module 4 — Paper Memory (chunker, Qdrant+SQLite store, hybrid matcher)."""
import numpy as np

from paperguard.memory.chunker import chunk_paper_ir, chunk_v2_pages
from paperguard.memory.matcher import hybrid_chunk_score, lexical_overlap, query_paper
from paperguard.memory.store import MemoryStore


class _FakeEmbedder:
    """Deterministic bag-of-hash embedder so tests run fast and offline."""
    dim = 64

    def encode(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, t in enumerate(texts):
            for w in t.lower().split():
                out[i, hash(w) % self.dim] += 1.0
            n = np.linalg.norm(out[i])
            if n > 0:
                out[i] /= n
        return out


class _FakeVerifier:
    """Offline wiring fixture only; real model quality is evaluated separately."""
    model_name = "fixture-sts"

    def predict(self, pairs):
        return [lexical_overlap(a, b) for a, b in pairs]


def _query(*args, **kwargs):
    return query_paper(*args, verifier=_FakeVerifier(), **kwargs)


def _sample_ir(abstract: str, intro: str, method: str) -> dict:
    return {
        "n_pages": 3,
        "front": {"title": {"text": "Test Paper"}, "abstract": {"text": abstract, "page": 1}},
        "sections": [
            {"id": "b1", "block": "b1", "title": "1 Introduction", "canonical": "introduction"},
            {"id": "b3", "block": "b3", "title": "2 Method", "canonical": "method"},
            {"id": "b5", "block": "b5", "title": "References", "canonical": "references"},
        ],
        "blocks": [
            {"id": "b0", "page": 1, "label": "abstract_block", "bbox": [10, 10, 100, 50], "text": abstract},
            {"id": "b1", "page": 1, "label": "section_heading", "bbox": [10, 60, 100, 75], "text": "1 Introduction"},
            {"id": "b2", "page": 1, "label": "body_text", "bbox": [10, 80, 200, 140], "text": intro},
            {"id": "b3", "page": 2, "label": "section_heading", "bbox": [10, 10, 100, 25], "text": "2 Method"},
            {"id": "b4", "page": 2, "label": "body_text", "bbox": [10, 30, 200, 120], "text": method},
            {"id": "b5", "page": 3, "label": "section_heading", "bbox": [10, 10, 100, 25], "text": "References"},
            {"id": "b6", "page": 3, "label": "references_block", "bbox": [10, 30, 200, 120], "text": "[1] Smith 2024 " * 20},
        ],
    }


def test_chunker_skips_references_and_splits_long_sections():
    long_sec = " ".join(f"token{i}" for i in range(420))
    ir = _sample_ir("We propose a robust transformer architecture for 3D point cloud segmentation on indoor scenes " * 3,
                    long_sec,
                    "Our encoder processes voxel features with sparse convolutions and cross-attention modules " * 4)
    chunks = chunk_paper_ir(ir)
    headings = [c["heading"] for c in chunks]
    assert "Abstract" in headings
    assert any("Introduction" in h for h in headings)
    assert any("(p.2)" in h for h in headings)          # long section split
    assert not any("References" in h for h in headings)  # references skipped


def test_chunk_v2_pages():
    words = "Title Paper ".split() + ("word " * 35).split()
    pages = [{
        "page": 1,
        "words": words,
        "blocks": [
            {"label": 11, "word_ids": [0, 1]},
            {"label": 0, "word_ids": list(range(2, len(words)))},
        ],
    }]
    meta, chunks = chunk_v2_pages(pages)
    assert meta["title"] == "Title Paper"
    assert len(chunks) == 1 and chunks[0]["heading"] == "Abstract"


def test_hybrid_store_and_query_ranks_copy_above_threshold_and_excludes_self(tmp_path):
    store = MemoryStore(tmp_path / "mem", dim=64)
    emb = _FakeEmbedder()
    try:
        abs_a = "We present SuperFlowNet for dense 3D scene flow estimation across dynamic autonomous driving benchmarks " * 3
        intro_a = "Scene flow estimation predicts 3D motion vectors for every LiDAR point between consecutive temporal frames " * 3
        meth_a = "Our architecture combines multi-scale voxel grouping with contrastive temporal alignment and iterative refinement " * 3
        ir_a = _sample_ir(abs_a, intro_a, meth_a)
        chunks_a = chunk_paper_ir(ir_a)
        store.upsert_paper(
            {"paper_id": "p_orig", "sha256": "sha_orig", "title": "SuperFlowNet", "source": "train_corpus", "year": 2025},
            chunks_a, emb.encode([c["text"] for c in chunks_a]),
        )

        # Unrelated paper
        ir_b = _sample_ir(
            "Quantum error correction stabilizes logical qubits inside superconducting lattices under cryogenic noise " * 3,
            "Surface codes arrange physical qubits on a planar grid measuring parity checks across stabilizer cycles " * 3,
            "Syndrome decoding maps parity violations onto minimum weight perfect matching graphs in real time " * 3,
        )
        chunks_b = chunk_paper_ir(ir_b)
        store.upsert_paper(
            {"paper_id": "p_other", "sha256": "sha_other", "title": "Quantum Codes", "source": "train_corpus", "year": 2024},
            chunks_b, emb.encode([c["text"] for c in chunks_b]),
        )

        assert store.stats()["papers"] == 2

        # 1. Exact/near-copy with different sha256 -> caught >= 50% with evidence
        rep = _query(ir_a, store, emb, sha256="sha_new_copy", min_similarity=0.50, top_k=5)
        assert len(rep["matches"]) == 1
        assert rep["matches"][0]["paper_id"] == "p_orig"
        assert rep["matches"][0]["similarity_pct"] >= 95.0
        assert rep["matches"][0]["evidence"][0]["kind"] == "exact"

        # 2. A different job with identical content is detected; only the actual source job is excluded
        rep_self = _query(ir_a, store, emb, sha256="sha_orig", min_similarity=0.50, top_k=5)
        assert rep_self["in_memory"] is False
        assert rep_self["matches"][0]["paper_id"] == "p_orig"
        rep_own = _query(ir_a, store, emb, paper_id="p_orig")
        assert rep_own["in_memory"] is True
        assert all(m["paper_id"] != "p_orig" for m in rep_own["matches"])

        # 3. Delete works cleanly
        assert store.delete_paper("p_orig") is True
        assert store.stats()["papers"] == 1
    finally:
        store.close()


def test_lexical_and_hybrid_scoring_bounds():
    s = "sparse convolutional encoder predicts bounding boxes for autonomous driving scenes"
    assert lexical_overlap(s, s) == 1.0
    assert lexical_overlap(s, "quantum chemistry molecular orbital energy") == 0.0
    score, sem, kind = hybrid_chunk_score(0.60, 0.0)
    assert score == 0.0 and sem == 0.0 and kind == "related"


def test_store_switches_between_numpy_ram_and_qdrant_by_threshold(tmp_path):
    emb = _FakeEmbedder()
    ir = _sample_ir(
        "Neural radiance fields reconstruct 3D scenes from sparse multi-view RGB images with volumetric rendering " * 3,
        "Ray marching samples color and density along camera rays through an MLP network trained end to end " * 3,
        "Positional encoding lifts coordinates into high frequency Fourier features improving fine geometric detail " * 3,
    )
    chunks = chunk_paper_ir(ir)
    vecs = emb.encode([c["text"] for c in chunks])

    # Small corpus -> numpy_ram mode
    store_np = MemoryStore(tmp_path / "m_np", dim=64, numpy_max_vectors=100)
    try:
        store_np.upsert_paper({"paper_id": "p1", "title": "NeRF", "source": "train_corpus", "batch": "AI01_K15"}, chunks, vecs)
        assert store_np.stats()["search_mode"] == "numpy_ram"
        rep_np = _query(ir, store_np, emb, min_similarity=0.50)
        assert rep_np["matches"][0]["paper_id"] == "p1"
        assert rep_np["matches"][0]["similarity_pct"] >= 95.0
    finally:
        store_np.close()

    # Over threshold -> auto-switches to qdrant batch mode with identical result
    store_qd = MemoryStore(tmp_path / "m_qd", dim=64, numpy_max_vectors=1)
    try:
        store_qd.upsert_paper({"paper_id": "p1", "title": "NeRF", "source": "train_corpus", "batch": "AI01_K15"}, chunks, vecs)
        assert store_qd.stats()["search_mode"] == "qdrant"
        rep_qd = _query(ir, store_qd, emb, min_similarity=0.50)
        assert rep_qd["matches"][0]["paper_id"] == "p1"
        assert rep_qd["matches"][0]["similarity_pct"] >= 95.0
    finally:
        store_qd.close()


def test_local_overlap_alert_when_one_section_exceeds_40_pct_lexical(tmp_path):
    emb = _FakeEmbedder()
    store = MemoryStore(tmp_path / "m_loc", dim=64)
    try:
        copied_method = "Our sparse voxel transformer aggregates local geometric neighborhoods using deformable cross attention layers " * 3
        orig = _sample_ir(
            "Dense LiDAR perception estimates 3D bounding boxes across urban highway scenes " * 3,
            "Autonomous vehicles rely on real-time point cloud encoders for safety critical planning " * 3,
            copied_method,
        )
        ch_orig = chunk_paper_ir(orig)
        store.upsert_paper(
            {"paper_id": "p_src", "title": "VoxelFormer", "source": "train_corpus", "batch": "AI01_K15"},
            ch_orig, emb.encode([c["text"] for c in ch_orig]),
        )

        # New paper is mostly unrelated, EXCEPT it copied 1 single section verbatim
        mixed = {
            "n_pages": 5,
            "front": {"abstract": {"text": "Clinical cardiology analyzes electrocardiogram waveforms for arrhythmia detection " * 3, "page": 1}},
            "sections": [],
            "blocks": [
                {"id": "b0", "page": 1, "label": "abstract_block", "bbox": [0, 0, 100, 40],
                 "text": "Clinical cardiology analyzes electrocardiogram waveforms for arrhythmia detection " * 3},
                {"id": "b1", "page": 1, "label": "section_heading", "bbox": [0, 50, 100, 60], "text": "1 Intro"},
                {"id": "b2", "page": 1, "label": "body_text", "bbox": [0, 65, 100, 120],
                 "text": "Hospital telemetry monitors atrial fibrillation across wearable patches over twenty four hours " * 3},
                {"id": "b3", "page": 2, "label": "section_heading", "bbox": [0, 10, 100, 20], "text": "2 Related"},
                {"id": "b4", "page": 2, "label": "body_text", "bbox": [0, 25, 100, 80],
                 "text": "Wavelet transforms extract frequency bands from noisy physiological heart rate signals " * 3},
                {"id": "b5", "page": 3, "label": "section_heading", "bbox": [0, 10, 100, 20], "text": "3 Copied Method"},
                {"id": "b6", "page": 3, "label": "body_text", "bbox": [0, 25, 100, 80], "text": copied_method},
            ],
        }
        rep = _query(mixed, store, emb, min_similarity=0.50, local_lexical_threshold=0.40)
        assert rep["matches"] == []                         # overall < 50%
        assert len(rep["local_alerts"]) == 1                # caught as local overlap!
        assert rep["local_alerts"][0]["paper_id"] == "p_src"
        assert rep["local_alerts"][0]["max_lexical_pct"] > 40.0
    finally:
        store.close()


def test_quote_grounding_tolerates_pdf_formatting():
    from paperguard.memory.explainer import validate_explanation
    ev = [{"evidence_id": "e1",
           "query_snippet": "We propose a novel classi-\nfication  model based on “attention” layers.",
           "match_snippet": "The ﬁne-tuned network uses attention\nlayers for classification."}]
    data = {"summary": "s", "limitations": "l", "claims": [{"evidence_id": "e1", "explanation": "x",
            "query_quote": 'novel classification model based on "attention" layers',
            "match_quote": "fine-tuned network uses attention layers"}]}
    assert validate_explanation(data, ev) is data


def test_quote_grounding_still_rejects_invented_text():
    import pytest
    from paperguard.memory.explainer import validate_explanation
    ev = [{"evidence_id": "e1", "query_snippet": "We use a ResNet backbone for images.",
           "match_snippet": "A transformer encoder processes the text."}]
    data = {"summary": "s", "limitations": "l", "claims": [{"evidence_id": "e1", "explanation": "x",
            "query_quote": "We use a ViT backbone for images", "match_quote": "transformer encoder processes"}]}
    with pytest.raises(ValueError):
        validate_explanation(data, ev)
