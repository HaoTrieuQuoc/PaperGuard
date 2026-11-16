"""Models on top of LukeModel.

PGNerModel : (A) word-level BIO head on a words-only pass (span proposer)
             (B) LUKE entity-span classifier: [h_start; h_end; h_entity; span-feature embeddings]
PGReModel  : one VALUE + all candidate heads as LUKE entities in a single forward;
             per slot (MODEL/DATASET/METRIC/SPLIT) a softmax over {NULL} U candidates, two head sets:
             're'   = direct relation (teacher RE),  'fact' = final fact slot (teacher FACT, incl. inheritance)
             + value-role head (absolute_result / relative_change / hyperparameter / ...).
"""
import json
import os

import torch
import torch.nn as nn

from .features import NER_LABELS, SPAN_CLASSES, SPAN_FEAT_SIZES, PAIR_FEAT_SIZES, VALUE_FEAT_SIZES
from .text_utils import ROLES, HEAD_TYPES
from .tokenization import ENTITY_MASK_ID

FEAT_DIM = 32


class FeatEmb(nn.Module):
    def __init__(self, sizes, dim=FEAT_DIM):
        super().__init__()
        self.embs = nn.ModuleList([nn.Embedding(s, dim) for s in sizes])
        self.out_dim = dim * len(sizes)

    def forward(self, x):  # (..., n_feats) long
        return torch.cat([emb(x[..., k].clamp(0, emb.num_embeddings - 1)) for k, emb in enumerate(self.embs)], -1)


def _luke_forward(luke, input_ids, attention_mask, token_type_ids, ent_pos=None, ent_mask=None, ent_tt=None):
    cfg = luke.config
    input_ids = input_ids.clamp(0, cfg.vocab_size - 1)                 # last-line guards against bad indices
    token_type_ids = token_type_ids.clamp(0, cfg.type_vocab_size - 1)
    if ent_pos is not None:
        T = input_ids.size(1)
        ent_pos = torch.where(ent_pos >= T, torch.full_like(ent_pos, -1), ent_pos)
        ent_tt = ent_tt.clamp(0, cfg.type_vocab_size - 1)
    kw = dict(input_ids=input_ids, attention_mask=attention_mask, token_type_ids=token_type_ids)
    if ent_pos is not None:
        kw.update(entity_ids=torch.full(ent_mask.shape, ENTITY_MASK_ID, dtype=torch.long, device=input_ids.device)
                  * ent_mask.long(),
                  entity_attention_mask=ent_mask.long(), entity_position_ids=ent_pos,
                  entity_token_type_ids=ent_tt)
    out = luke(**kw, return_dict=True)
    return out.last_hidden_state, getattr(out, "entity_last_hidden_state", None)


def _gather(h, idx):  # h (B,T,H), idx (B,E) -> (B,E,H)
    return torch.gather(h, 1, idx.clamp(0, h.size(1) - 1).unsqueeze(-1).expand(-1, -1, h.size(-1)))


class PGNerModel(nn.Module):
    def __init__(self, luke, dropout=0.1):
        super().__init__()
        self.luke = luke
        H = luke.config.hidden_size
        self.drop = nn.Dropout(dropout)
        self.bio = nn.Linear(H, len(NER_LABELS))
        self.feat = FeatEmb(SPAN_FEAT_SIZES)
        self.span_mlp = nn.Sequential(nn.Linear(3 * H + self.feat.out_dim, H), nn.GELU(), nn.Dropout(dropout),
                                      nn.Linear(H, len(SPAN_CLASSES)))

    def bio_logits(self, input_ids, attention_mask, token_type_ids):
        h, _ = _luke_forward(self.luke, input_ids, attention_mask, token_type_ids)
        return self.bio(self.drop(h))

    def span_logits(self, input_ids, attention_mask, token_type_ids, ent_pos, ent_mask, span_start, span_end,
                    span_feats):
        ent_tt = torch.zeros_like(ent_mask, dtype=torch.long)
        h, he = _luke_forward(self.luke, input_ids, attention_mask, token_type_ids, ent_pos, ent_mask, ent_tt)
        hs, hend = _gather(h, span_start), _gather(h, span_end)
        x = torch.cat([hs, hend, he, self.feat(span_feats)], -1)
        return self.span_mlp(self.drop(x))


class PGReModel(nn.Module):
    N_SETS = 2

    def __init__(self, luke, dropout=0.1):
        super().__init__()
        self.luke = luke
        H = luke.config.hidden_size
        self.drop = nn.Dropout(dropout)
        self.pf = FeatEmb(PAIR_FEAT_SIZES, 24)
        self.vf = FeatEmb(VALUE_FEAT_SIZES, 32)
        self.pair = nn.Sequential(nn.Linear(4 * H + self.pf.out_dim, H), nn.GELU(), nn.Dropout(dropout))
        n_heads = self.N_SETS * len(HEAD_TYPES)
        self.pair_out = nn.Linear(H, n_heads)
        self.null = nn.Sequential(nn.Linear(2 * H + self.vf.out_dim, H), nn.GELU(), nn.Dropout(dropout),
                                  nn.Linear(H, n_heads))
        self.role = nn.Sequential(nn.Linear(2 * H + self.vf.out_dim, H), nn.GELU(), nn.Dropout(dropout),
                                  nn.Linear(H, len(ROLES)))

    def forward(self, input_ids, attention_mask, token_type_ids, ent_pos, ent_mask, ent_tt, pair_feats,
                cand_types, value_feats):
        h, he = _luke_forward(self.luke, input_ids, attention_mask, token_type_ids, ent_pos, ent_mask, ent_tt)
        hv = he[:, 0]                                    # (B,H) the VALUE entity
        hc = he[:, 1:]                                   # (B,C,H) candidates
        cls = h[:, 0]
        vf = self.vf(value_feats)
        C = hc.size(1)
        hv_e = hv.unsqueeze(1).expand(-1, C, -1)
        x = torch.cat([hv_e, hc, hv_e * hc, (hv_e - hc).abs(), self.pf(pair_feats)], -1)
        pair = self.pair_out(self.pair(self.drop(x)))    # (B,C,S*T)
        null = self.null(self.drop(torch.cat([hv, cls, vf], -1)))  # (B,S*T)
        cmask = ent_mask[:, 1:].bool()                   # valid candidates
        n_t = len(HEAD_TYPES)
        type_ok = torch.stack([(cand_types == (k % n_t)) for k in range(pair.size(-1))], -1)  # (B,C,S*T)
        pair = pair.float().masked_fill(~(type_ok & cmask.unsqueeze(-1)), -1e4)
        logits = torch.cat([null.float().unsqueeze(1), pair], 1)   # (B,1+C,S*T)
        role = self.role(self.drop(torch.cat([hv, cls, vf], -1)))
        return logits.transpose(1, 2), role.float()      # (B,S*T,1+C), (B,R)


# ------------------------------------------------------------------ save / load
def save_model(model, out_dir, tokenizer, kind, extra=None, dtype="fp16"):
    from safetensors.torch import save_file
    os.makedirs(out_dir, exist_ok=True)
    sd = {k: v.detach().cpu().contiguous() for k, v in model.state_dict().items()}
    if dtype == "fp16":
        sd = {k: (v.half() if v.is_floating_point() else v) for k, v in sd.items()}
    save_file(sd, os.path.join(out_dir, "model.safetensors"), metadata={"format": "pt", "kind": kind})
    model.luke.config.save_pretrained(out_dir)       # config.json (LukeConfig, shrunk entity vocab)
    tokenizer.save_pretrained(out_dir)
    head = {"kind": kind, "class": type(model).__name__, "ner_labels": NER_LABELS, "span_classes": SPAN_CLASSES,
            "roles": ROLES, "head_types": HEAD_TYPES, "weights_dtype": dtype}
    head.update(extra or {})
    with open(os.path.join(out_dir, "head_config.json"), "w", encoding="utf-8") as f:
        json.dump(head, f, indent=2)


def load_model(model_dir, device="cpu"):
    from safetensors.torch import load_file
    from transformers import LukeConfig, LukeModel
    with open(os.path.join(model_dir, "head_config.json"), encoding="utf-8") as f:
        head = json.load(f)
    cfg = LukeConfig.from_pretrained(model_dir)
    luke = LukeModel(cfg, add_pooling_layer=False)
    model = PGNerModel(luke) if head["kind"] == "ner" else PGReModel(luke)
    sd = load_file(os.path.join(model_dir, "model.safetensors"))
    sd = {k: v.float() if v.is_floating_point() else v for k, v in sd.items()}
    missing, unexpected = model.load_state_dict(sd, strict=False)
    missing = [m for m in missing if "position_ids" not in m]
    if missing or unexpected:
        print(f"[load_model] missing={missing[:5]} unexpected={unexpected[:5]}")
    model.to(device).eval()
    return model, head
