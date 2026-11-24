"""Faster LayoutLMv3 self-attention for inference.

The stock implementation re-adds the relative 1D + 2D position bias ([B, 12, 709, 709]) and runs the
CogView softmax (several element-wise passes over the same tensor) in every one of the 12 layers. On a
laptop GPU those memory-bound passes cost more than the matrix multiplications. Here the full additive bias
(relative positions / sqrt(d) + padding mask) is built once per forward pass and every layer calls
``scaled_dot_product_attention`` with it. CogView's softmax is the ordinary softmax shifted by the row max,
so the result is the same up to floating-point rounding (checked against the stock path in tests).
"""
import math

import torch
import torch.nn.functional as F
from transformers.models.layoutlmv3 import modeling_layoutlmv3 as m

_cache = {"key": None, "bias": None}


def _combined_bias(self, attention_mask, rel_pos, rel_2d_pos, dtype):
    key = (id(attention_mask), id(rel_pos), id(rel_2d_pos))
    if _cache["key"] != key:
        scale = math.sqrt(self.attention_head_size)
        bias = None
        if self.has_relative_attention_bias and rel_pos is not None:
            bias = rel_pos if rel_2d_pos is None or not self.has_spatial_attention_bias else rel_pos + rel_2d_pos
            bias = bias / scale
        if attention_mask is not None:
            bias = attention_mask if bias is None else bias + attention_mask
        if bias is not None:
            # the memory-efficient kernel wants the key dimension padded to a multiple of 16; padding once
            # here (and handing out a view) avoids a pad copy inside every one of the 12 layers
            n = bias.shape[-1]
            pad = (-n) % 16
            bias = bias.expand(-1, self.num_attention_heads, -1, -1).to(dtype)
            bias = F.pad(bias, (0, pad))[..., :n] if pad else bias.contiguous()
        _cache["key"], _cache["bias"] = key, bias
    return _cache["bias"]


def _sdpa_forward(self, hidden_states, attention_mask=None, head_mask=None, output_attentions=False,
                  rel_pos=None, rel_2d_pos=None):
    if output_attentions or head_mask is not None or self.training:
        return _stock_forward(self, hidden_states, attention_mask, head_mask, output_attentions, rel_pos, rel_2d_pos)
    # Transformers 4.57+ inlines this reshape and no longer exposes transpose_for_scores.
    # Use tensor operations directly so the patch also works with older checkpoints/versions.
    shape = (*hidden_states.shape[:2], self.num_attention_heads, self.attention_head_size)
    q = self.query(hidden_states).reshape(shape).transpose(1, 2)
    k = self.key(hidden_states).reshape(shape).transpose(1, 2)
    v = self.value(hidden_states).reshape(shape).transpose(1, 2)
    bias = _combined_bias(self, attention_mask, rel_pos, rel_2d_pos, q.dtype)
    if bias is not None and bias.shape[0] != q.shape[0]:
        bias = bias.expand(q.shape[0], -1, -1, -1)
    ctx = F.scaled_dot_product_attention(q, k, v, attn_mask=bias)
    ctx = ctx.permute(0, 2, 1, 3).reshape(hidden_states.shape[0], hidden_states.shape[1], self.all_head_size)
    return (ctx,)


_stock_forward = m.LayoutLMv3SelfAttention.forward


def reset():
    """Call before every model forward: tensor ids can be reused once the previous batch is freed."""
    _cache["key"] = _cache["bias"] = None


def enable(on: bool = True):
    m.LayoutLMv3SelfAttention.forward = _sdpa_forward if on else _stock_forward
    reset()
