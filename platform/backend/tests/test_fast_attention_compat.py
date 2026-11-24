"""SDPA compatibility and parity against the installed Transformers implementation."""
import pytest
import torch
from transformers import LayoutLMv3Config
from transformers.models.layoutlmv3.modeling_layoutlmv3 import LayoutLMv3SelfAttention

from paperguard.layout import fast_attention as fa


@pytest.mark.parametrize("batch,length", [(1, 5), (2, 17)])
@pytest.mark.parametrize("position_bias", [True, False])
def test_sdpa_matches_stock_without_private_transpose_helper(batch, length, position_bias):
    torch.manual_seed(42)
    cfg = LayoutLMv3Config(hidden_size=32, num_attention_heads=4,
                          has_relative_attention_bias=position_bias,
                          has_spatial_attention_bias=position_bias,
                          attention_probs_dropout_prob=0)
    attention = LayoutLMv3SelfAttention(cfg).eval()
    # Simulate new Transformers even when tests run on an older supported version.
    attention.transpose_for_scores = lambda *_: (_ for _ in ()).throw(AssertionError("private helper must not be used"))
    hidden = torch.randn(batch, length, 32)
    bias = torch.randn(batch, 4, length, length) * .1 if position_bias else None
    spatial = torch.randn(batch, 4, length, length) * .1 if position_bias else None
    mask = torch.zeros(batch, 1, 1, length)
    mask[..., -1] = torch.finfo(torch.float32).min
    try:
        fa.enable(False)
        # The stock implementation of older versions uses the helper itself.
        del attention.transpose_for_scores
        with torch.inference_mode():
            expected = attention(hidden, attention_mask=mask, rel_pos=bias, rel_2d_pos=spatial)[0]
        attention.transpose_for_scores = lambda *_: (_ for _ in ()).throw(AssertionError("private helper must not be used"))
        fa.enable(True)
        with torch.inference_mode():
            actual = attention(hidden, attention_mask=mask, rel_pos=bias, rel_2d_pos=spatial)[0]
        torch.testing.assert_close(actual, expected, rtol=1e-5, atol=1e-6)
    finally:
        fa.enable(False)


def test_output_attentions_uses_stock_fallback():
    attention = LayoutLMv3SelfAttention(LayoutLMv3Config(hidden_size=32, num_attention_heads=4)).eval()
    hidden = torch.randn(1, 3, 32)
    bias = torch.zeros(1, 4, 3, 3)
    try:
        fa.enable(True)
        with torch.inference_mode():
            result = attention(hidden, output_attentions=True, rel_pos=bias, rel_2d_pos=bias)
        assert len(result) == 2 and result[1].shape == (1, 4, 3, 3)
    finally:
        fa.enable(False)
