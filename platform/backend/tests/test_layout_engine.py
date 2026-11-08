"""The fast inference path must give exactly what the training-time code gives."""
import numpy as np
import pytest
import torch

from conftest import SAMPLE_PDF, need


def test_manual_tokenisation_matches_hf_tokenizer(engine):
    """_build_chunks wraps Rust-tokenised words itself; it must equal LayoutLMv3TokenizerFast output."""
    from paperguard.parsing.document import parse_document

    doc = parse_document(str(need(SAMPLE_PDF)))
    pages = doc.pages[:4]
    prepared, items, enc = engine._build_chunks(pages, doc.n_pages)
    for k, (i, s, e) in enumerate(items):
        ref = engine.tok(pages[i]["words"][s:e], boxes=prepared[i]["boxes"][s:e].tolist(), truncation=True,
                         max_length=512, padding="max_length", return_tensors="np")
        assert (ref["input_ids"][0] == enc["input_ids"][k]).all()
        assert (ref["bbox"][0] == enc["bbox"][k]).all()
        assert (ref["attention_mask"][0] == enc["attention_mask"][k]).all()


@pytest.mark.skipif(not torch.cuda.is_available(), reason="needs a GPU to compare quickly")
def test_fast_attention_same_labels(engine):
    """SDPA attention + dynamic padding must not change any word label."""
    from paperguard.layout import fast_attention
    from paperguard.parsing.document import parse_document

    doc = parse_document(str(need(SAMPLE_PDF)))
    pages = doc.pages[:6]
    fast = engine.predict(pages, n_pages=doc.n_pages)
    fast_attention.enable(False)
    try:
        slow = engine.predict(pages, n_pages=doc.n_pages)
    finally:
        fast_attention.enable(True)
    for a, b in zip(fast["pages"], slow["pages"]):
        assert a["labels"] == b["labels"]
        assert np.allclose(a["label_probs"], b["label_probs"], atol=2e-2)
