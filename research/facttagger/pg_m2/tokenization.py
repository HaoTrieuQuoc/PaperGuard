"""Word-level tokenization (cached) and LUKE base-model surgery.

Inputs are built word by word (each PDF word -> BPE pieces with a leading space), so every
span / entity position is known in token space without character offset bookkeeping.
"""
import torch.nn as nn

from .text_utils import N_TOKEN_TYPES

MAX_PIECES_PER_WORD = 12


class WordTokenizer:
    def __init__(self, hf_tok, vocab_size=None):
        self.tok = hf_tok
        self.cache = {}
        self.vocab_size = vocab_size
        self.n_fixed = 0              # words whose pieces had out-of-vocab / special ids (mapped to <unk>)
        self.fixed_examples = []
        self.cls = hf_tok.cls_token_id if hf_tok.cls_token_id is not None else hf_tok.bos_token_id
        self.sep = hf_tok.sep_token_id if hf_tok.sep_token_id is not None else hf_tok.eos_token_id
        self.pad = hf_tok.pad_token_id if hf_tok.pad_token_id is not None else 1
        self.unk = hf_tok.unk_token_id if hf_tok.unk_token_id is not None else 3
        self.special = set(i for i in (getattr(hf_tok, "all_special_ids", None) or []) if i is not None) - {self.unk}

    def set_vocab_size(self, n):
        self.vocab_size = int(n)
        self.cache.clear()

    def word(self, w):
        ids = self.cache.get(w)
        if ids is None:
            pieces = self.tok.tokenize(" " + w) if w else []
            ids = self.tok.convert_tokens_to_ids(pieces)[:MAX_PIECES_PER_WORD] or [self.unk]
            # PDF text may contain strings such as "[MASK]", "<s>", "<ent>" that the tokenizer maps to special /
            # added-token ids; ids outside the model vocabulary crash CUDA embedding lookups -> map to <unk>.
            V = self.vocab_size
            bad = [i for i in ids if i is None or i in self.special or (V is not None and (i >= V or i < 0))]
            if bad:
                ids = [self.unk if (i is None or i in self.special or (V is not None and (i >= V or i < 0))) else i
                       for i in ids]
                self.n_fixed += 1
                if len(self.fixed_examples) < 8:
                    self.fixed_examples.append((w[:40], bad[:3]))
            if len(self.cache) < 400_000:
                self.cache[w] = ids
        return ids


def load_tokenizer(name_or_path):
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(name_or_path)
    return tok


def entity_special_ids(tok):
    """Return original ids of [PAD], [UNK], [MASK] in the LUKE entity vocab (fallback 0,1,2)."""
    ev = getattr(tok, "entity_vocab", None) or {}
    pad = ev.get("[PAD]", 0)
    unk = ev.get("[UNK]", 1)
    mask = ev.get("[MASK]", 2)
    return [pad, unk, mask]


def _resize_type_embeddings(emb: nn.Embedding, n_new):
    old = emb.weight.data
    new = nn.Embedding(n_new, old.shape[1])
    new.weight.data[:] = old[0:1].expand(n_new, -1)       # every new type starts identical to type 0
    return new


def build_base(name_or_path, tok, grad_ckpt=False):
    """Load LukeModel, shrink the 500k entity vocabulary to [PAD,UNK,MASK] (we only use [MASK]
    entities, as in LUKE span/pair classification) and enlarge token-type embeddings so that
    layout + dictionary/entity-type tags can be injected as token types."""
    from transformers import LukeModel
    model = LukeModel.from_pretrained(name_or_path, add_pooling_layer=False)
    cfg = model.config
    if cfg.entity_vocab_size > 3:
        keep = entity_special_ids(tok)
        ee = model.entity_embeddings.entity_embeddings
        new = nn.Embedding(len(keep), ee.weight.shape[1], padding_idx=0)
        new.weight.data[:] = ee.weight.data[keep]
        model.entity_embeddings.entity_embeddings = new
        cfg.entity_vocab_size = len(keep)
    if cfg.type_vocab_size != N_TOKEN_TYPES:
        model.embeddings.token_type_embeddings = _resize_type_embeddings(
            model.embeddings.token_type_embeddings, N_TOKEN_TYPES)
        model.entity_embeddings.token_type_embeddings = _resize_type_embeddings(
            model.entity_embeddings.token_type_embeddings, N_TOKEN_TYPES)
        cfg.type_vocab_size = N_TOKEN_TYPES
    if grad_ckpt:
        try:
            model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        except TypeError:
            model.gradient_checkpointing_enable()
        except Exception as ex:  # pragma: no cover
            print(f"[warn] gradient checkpointing not available: {ex}")
    return model


def empty_base_from_config(cfg_path_or_obj):
    from transformers import LukeConfig, LukeModel
    cfg = cfg_path_or_obj if not isinstance(cfg_path_or_obj, str) else LukeConfig.from_pretrained(cfg_path_or_obj)
    return LukeModel(cfg, add_pooling_layer=False)


ENTITY_MASK_ID = 2   # index of [MASK] after shrinking
