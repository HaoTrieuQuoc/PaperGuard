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
        rep = query_paper(ir_a, store, emb, sha256="sha_new_copy", min_similarity=0.50, top_k=5)
        assert len(rep["matches"]) == 1
        assert rep["matches"][0]["paper_id"] == "p_orig"
        assert rep["matches"][0]["similarity_pct"] >= 95.0
        assert rep["matches"][0]["evidence"][0]["kind"] == "exact"

        # 2. Same sha256 -> excluded (never reports itself as plagiarism)
        rep_self = query_paper(ir_a, store, emb, sha256="sha_orig", min_similarity=0.50, top_k=5)
        assert rep_self["in_memory"] is True
        assert all(m["paper_id"] != "p_orig" for m in rep_self["matches"])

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
