"""PGLayoutNet v2, inference part of kaggle/p2_pglayoutnet/p2_pglayoutnet.py (same module names, so the
trained safetensors load unchanged)."""
import torch
import torch.nn as nn
from transformers import LayoutLMv3ForTokenClassification

from .features import N_DENSITY, N_DOCPOS, N_FONT, N_REGION, N_RKIND, N_SIZE


def pairwise_geometry(boxes):
    x0, y0, x1, y1 = boxes.unbind(-1)
    w = (x1 - x0).clamp(min=1e-3)
    h = (y1 - y0).clamp(min=1e-3)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    dx = cx[:, None, :] - cx[:, :, None]
    dy = cy[:, None, :] - cy[:, :, None]
    gap_below = y0[:, None, :] - y1[:, :, None]
    gap_above = y0[:, :, None] - y1[:, None, :]
    ov = (torch.minimum(x1[:, :, None], x1[:, None, :]) - torch.maximum(x0[:, :, None], x0[:, None, :])).clamp(min=0)
    hov = ov / torch.minimum(w[:, :, None], w[:, None, :])
    lh = torch.log(h[:, None, :] / h[:, :, None])
    lw = torch.log(w[:, None, :] / w[:, :, None])
    dist = torch.sqrt(dx ** 2 + dy ** 2 + 1e-6)
    return torch.stack([dx, dy, gap_below, gap_above, hov, lh, lw, dist], dim=-1)


class BlockContextHead(nn.Module):
    def __init__(self, hidden, num_labels, n_layers=2, n_heads=8, ff=1024, dropout=0.1, rel_hidden=64):
        super().__init__()
        self.n_heads = n_heads
        self.box_proj = nn.Linear(4, hidden)
        self.docpos_emb = nn.Embedding(N_DOCPOS, hidden)
        self.rel_mlp = nn.Sequential(nn.Linear(8, rel_hidden), nn.GELU(), nn.Linear(rel_hidden, n_heads))
        layer = nn.TransformerEncoderLayer(hidden, n_heads, ff, dropout, batch_first=True, norm_first=True)
        self.encoder = nn.TransformerEncoder(layer, n_layers, enable_nested_tensor=False)
        self.norm = nn.LayerNorm(hidden)
        self.out = nn.Linear(hidden, num_labels)

    def forward(self, seq, block_index, block_boxes, docpos):
        B, L, H = seq.shape
        NB = block_boxes.shape[1]
        onehot = (block_index[:, None, :] == torch.arange(NB, device=seq.device)[None, :, None]).to(seq.dtype)
        count = onehot.sum(-1, keepdim=True)
        valid = count.squeeze(-1) > 0
        x = onehot @ seq / count.clamp(min=1)
        x = x + self.box_proj(block_boxes.to(seq.dtype))
        x = x + self.docpos_emb(docpos)[:, None, :].to(seq.dtype)
        bias = self.rel_mlp(pairwise_geometry(block_boxes.float()).to(self.rel_mlp[0].weight.dtype))
        bias = bias.permute(0, 3, 1, 2).float().masked_fill(~valid[:, None, None, :], -1e4)
        x = self.encoder(x, mask=bias.reshape(B * self.n_heads, NB, NB).to(x.dtype))
        block_logits = self.out(self.norm(x))
        token_from_block = torch.einsum("bnl,bnc->blc", onehot, block_logits)
        return block_logits, token_from_block


class PGLayoutNet(LayoutLMv3ForTokenClassification):
    def __init__(self, config):
        super().__init__(config)
        h = config.hidden_size
        self.size_emb = nn.Embedding(N_SIZE, h)
        self.bold_emb = nn.Embedding(3, h)
        self.italic_emb = nn.Embedding(3, h)
        self.font_emb = nn.Embedding(N_FONT, h)
        self.region_emb = nn.Embedding(N_REGION, h)
        self.region_kind_emb = nn.Embedding(N_RKIND, h)
        self.region_dens_emb = nn.Embedding(N_DENSITY, h)
        self.block_head = BlockContextHead(h, config.num_labels)

    def forward(self, input_ids, bbox, attention_mask, pixel_values, style_ids, block_index, block_boxes, docpos):
        emb = self.layoutlmv3.embeddings
        s = style_ids
        inputs_embeds = emb.word_embeddings(input_ids) + self.size_emb(s[..., 0]) + self.bold_emb(s[..., 1]) \
            + self.italic_emb(s[..., 2]) + self.font_emb(s[..., 3]) + self.region_emb(s[..., 4]) \
            + self.region_kind_emb(s[..., 5]) + self.region_dens_emb(s[..., 6])
        position_ids = emb.create_position_ids_from_input_ids(input_ids, emb.padding_idx)
        out = self.layoutlmv3(inputs_embeds=inputs_embeds, position_ids=position_ids, bbox=bbox,
                              attention_mask=attention_mask, pixel_values=pixel_values)
        seq = out[0][:, :input_ids.shape[1]]
        token_logits = self.classifier(self.dropout(seq))
        block_logits, token_from_block = self.block_head(seq, block_index, block_boxes, docpos)
        return token_logits + token_from_block, block_logits
