# %% [markdown]
# # PGLayoutNet — LayoutLMv3 + Style / Graphic / Doc-Position Embeddings + Block Context Head + Focal Loss
#
# Built on B2 (LayoutLMv3-base, same data / chunking / protocol / outputs). Changes, each motivated by
# the B2 error analysis (`research/layoutnet/notebooks/b2_layoutlmv3_evaluation.ipynb`):
#
# | Module | Error it targets (B2, test) |
# |---|---|
# | **Style Embedding** — font-size ratio to the page body size, bold, italic, font family group (regular / math / mono / sans / unknown) | `equation→body_text` (62), `section_heading→body_text` (19) |
# | **Graphic-Context Embedding** — word lies on a painted region (vector/raster graphic) + region size | text inside figures → body/equation/table (77) |
# | **Focal loss** (γ=2) | rare classes, `abstract_block` precision |
# | **Document-Position Embedding** — where the page sits in the paper (first / early / middle / late / last) | `abstract_block` precision, `references_block → body_text` |
# | **Block Context Head** — token states mean-pooled per PDF block → 2-layer Transformer over the blocks of the chunk with a learned 2D-distance attention bias → block logits added back to every token of the block | mixed labels inside a block, `caption ↔ table`, short headings; block-level output for the Format Engine |
# | **Block vote** (post-processing) — words of one PDF block take the block's majority label | blocks with mixed word labels (17% error rate) |
#
# The extra embeddings are added to the word embeddings **before** the LayoutLMv3 encoder and are
# **zero-initialised**, so training starts exactly from B2's pretrained model.
# `VARIANT` switches modules off for ablations.

# %%
!pip install -q -U transformers accelerate

# %%
import glob
import gzip
import json
import os
import re
import shutil
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image
from transformers import (EarlyStoppingCallback, LayoutLMv3ForTokenClassification, LayoutLMv3Processor, Trainer,
                          TrainerCallback, TrainingArguments, set_seed)
from transformers.modeling_outputs import TokenClassifierOutput

# Which modules are on (ablations flip these and change the name).
VARIANT = {"name": "p1_pglayoutnet", "use_style": True, "use_graphic": True, "use_docpos": True,
           "use_block_head": True, "block_loss_weight": 1.0, "focal_gamma": 2.0, "block_vote": True}

# Shared protocol (copy of research/layoutnet/configs/train_protocol.json) — identical across all models.
PROTOCOL = {
    "version": 1, "seed": 42, "global_batch_size": 16, "max_epochs": 20, "early_stopping_patience": 5,
    "time_limit_hours": 10.0, "optimizer": "AdamW", "weight_decay": 0.01, "lr_schedule": "cosine",
    "warmup_fraction": 0.06, "mixed_precision": "fp16", "augmentation": "none",
    "model_selection": "best epoch on val", "learning_rate": 3e-05,
}
SEED = PROTOCOL["seed"]
set_seed(SEED)
# PG_* env vars allow a quick local smoke test outside Kaggle.
IMG_ROOT = Path(os.environ.get("PG_IMG_ROOT") or Path(glob.glob("/kaggle/input/**/data.yaml", recursive=True)[0]).parent)
DATA_ROOT = Path(os.environ.get("PG_DATA_ROOT") or Path(glob.glob("/kaggle/input/**/train.jsonl*", recursive=True)[0]).parent)
WORK = Path(os.environ.get("PG_WORK", "/kaggle/working"))
SMOKE = int(os.environ.get("PG_SMOKE", "0"))  # >0: use only N pages per split and a few steps
NAME = VARIANT["name"]
OUT = WORK / NAME
CLASS_NAMES = json.load(open(DATA_ROOT / "labels.json"))
IGNORE_ID = CLASS_NAMES.index("ignore")
MODEL_ID = "microsoft/layoutlmv3-base"
MAX_LEN = 512
TIME_LIMIT_H = PROTOCOL["time_limit_hours"]
print(VARIANT, "\nimages:", IMG_ROOT, "| data:", DATA_ROOT, "| GPUs:", torch.cuda.device_count())

processor = LayoutLMv3Processor.from_pretrained(MODEL_ID, apply_ocr=False)
tok = processor.tokenizer

# %% [markdown]
# ## Word-level style and graphic features (all from the PDF parser output)
# Every feature is a small integer id; id 0 is reserved for special/padding tokens.

# %%
SIZE_EDGES = [0.7, 0.85, 0.95, 1.05, 1.2, 1.5, 2.0]          # ratio to the page's body font size -> ids 1..8
N_SIZE = len(SIZE_EDGES) + 2
REGION_EDGES = [0.01, 0.05, 0.15, 0.4]                        # region area / page area -> ids 2..6 (1 = not on a graphic)
N_REGION = len(REGION_EDGES) + 3
DOCPOS = ["first", "early", "middle", "late", "last"]          # ids 1..5 (page position in the paper)
N_DOCPOS = len(DOCPOS) + 1
MAX_BLOCKS = 128                                              # PDF blocks per 512-token chunk (extra -> token head only)
FONT_GROUPS = ["regular", "math", "mono", "sans", "unknown"]  # ids 1..5
N_FONT = len(FONT_GROUPS) + 1
MATH_RE = re.compile(r"CMMI|CMSY|CMEX|CMBSY|CMMIB|MSBM|MSAM|EUFM|EUSM|RSFS|Math|Symbol|STIX|wasy|esint", re.I)
MONO_RE = re.compile(r"CMTT|SFTT|Courier|Mono|Inconsolata|Consolas|txtt", re.I)
SANS_RE = re.compile(r"Arial|Helvetica|DejaVuSans|Calibri|CMSS|SFSS|Verdana|Roboto|Sans", re.I)
UNKNOWN_RE = re.compile(r"^(F\d+|T\d+|Type3)$")
BOLD_RE = re.compile(r"bold|black|heavy|semibold|demi|CMBX|SFBX|CMB\d|CMSSBX|\.B$|-B$|Medi", re.I)
ITALIC_RE = re.compile(r"italic|oblique|CMTI|SFTI|CMSL|SFSL|CMMI", re.I)


def font_group(name):
    if MATH_RE.search(name):
        return 2
    if MONO_RE.search(name):
        return 3
    if SANS_RE.search(name):
        return 4
    if UNKNOWN_RE.match(name):
        return 5
    return 1


def docpos_id(page, n_pages):
    if page == 1:
        return 1
    if page == n_pages:
        return 5
    f = (page - 1) / max(n_pages - 1, 1)
    return 2 if f <= 1 / 3 else (3 if f <= 2 / 3 else 4)


def word_features(r, w, h):
    sizes = np.asarray(r["font_size"], dtype=np.float32)
    body = float(np.median(sizes)) if len(sizes) else 10.0
    size_id = (np.digitize(sizes / max(body, 1e-3), SIZE_EDGES) + 1).astype(np.int8)
    fonts = r["fonts"]
    fid = np.asarray(r["font_id"])
    grp_of_font = np.array([font_group(f) for f in fonts], dtype=np.int8)
    bold_of_font = np.array([bool(BOLD_RE.search(f)) for f in fonts])
    ital_of_font = np.array([bool(ITALIC_RE.search(f)) for f in fonts])
    bold = (np.asarray(r["bold"], dtype=bool) | bold_of_font[fid]).astype(np.int8) + 1
    italic = (np.asarray(r["italic"], dtype=bool) | ital_of_font[fid]).astype(np.int8) + 1
    grp = grp_of_font[fid]
    # graphic context: smallest painted region containing the word centre
    region = np.ones(len(sizes), dtype=np.int8)
    if r["regions"]:
        rb = np.asarray([g["bbox"] for g in r["regions"]], dtype=np.float32)
        area = (rb[:, 2] - rb[:, 0]) * (rb[:, 3] - rb[:, 1]) / (w * h)
        wb = np.asarray(r["bboxes"], dtype=np.float32)
        cx, cy = (wb[:, 0] + wb[:, 2]) / 2, (wb[:, 1] + wb[:, 3]) / 2
        inside = (cx[:, None] >= rb[None, :, 0]) & (cx[:, None] <= rb[None, :, 2]) & \
                 (cy[:, None] >= rb[None, :, 1]) & (cy[:, None] <= rb[None, :, 3])
        has = inside.any(1)
        smallest = np.where(inside, area[None, :], np.inf).argmin(1)
        region[has] = (np.digitize(area[smallest[has]], REGION_EDGES) + 2).astype(np.int8)
    return np.stack([size_id, bold, italic, grp, region], axis=1)  # (n_words, 5)

# %% [markdown]
# ## Load pages, normalise boxes to 0–1000, chunk to ≤ 510 sub-tokens (same rule as B2)

# %%
def load_split(split):
    pages = []
    # Kaggle unpacks uploaded .gz files, so accept both forms.
    path = DATA_ROOT / f"{split}.jsonl.gz"
    opener = gzip.open if path.exists() else open
    with opener(path if path.exists() else DATA_ROOT / f"{split}.jsonl", "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if not r["words"]:
                continue
            w, h = r["page_size"]
            b = np.asarray(r["bboxes"], dtype=np.float32)
            b = b / np.array([w, h, w, h], dtype=np.float32) * 1000
            b = np.clip(np.round(b), 0, 1000).astype(np.int16)
            b[:, 2] = np.maximum(b[:, 2], b[:, 0])
            b[:, 3] = np.maximum(b[:, 3], b[:, 1])
            if SMOKE and len(pages) >= SMOKE:
                break
            pages.append({"id": r["id"], "paper": r["paper"], "page": r["page"], "image": r["image"],
                          "words": r["words"], "boxes": b,
                          "labels": np.asarray(r["word_labels"], dtype=np.int16),
                          "feats": word_features(r, w, h), "block_ids": np.asarray(r["block_ids"])})
    # papers are never split across train/val/test, so the max page within the split is the paper length
    n_pages = {}
    for p in pages:
        n_pages[p["paper"]] = max(n_pages.get(p["paper"], 0), p["page"])
    for p in pages:
        p["docpos"] = docpos_id(p["page"], n_pages[p["paper"]])
    return pages


def chunk_page(p, max_tokens=MAX_LEN - 2):
    enc = tok(p["words"], boxes=p["boxes"].tolist(), add_special_tokens=False, truncation=False)
    counts = np.bincount([i for i in enc.word_ids() if i is not None], minlength=len(p["words"]))
    chunks, start, acc = [], 0, 0
    for i, c in enumerate(counts):
        if acc + c > max_tokens and i > start:
            chunks.append((start, i))
            start, acc = i, 0
        acc += c
    chunks.append((start, len(p["words"])))
    return chunks


t0 = time.time()
pages = {s: load_split(s) for s in ("train", "val", "test")}
for split, ps in pages.items():
    for p in ps:
        p["chunks"] = chunk_page(p)
    n_chunks = sum(len(p["chunks"]) for p in ps)
    print(f"{split}: {len(ps)} pages -> {n_chunks} chunks ({n_chunks / len(ps):.2f}/page)")
print(f"prepared in {time.time() - t0:.0f}s")
allf = np.concatenate([p["feats"] for p in pages["train"]])
for k, name in enumerate(["size", "bold", "italic", "font_group", "region"]):
    print(f"  {name:10s}", dict(zip(*np.unique(allf[:, k], return_counts=True))))
print("  docpos    ", dict(Counter(p["docpos"] for p in pages["train"])))
max_blocks = max(len(np.unique(p["block_ids"][s:e])) for ps in pages.values() for p in ps for s, e in p["chunks"])
print(f"  max PDF blocks per chunk: {max_blocks} (MAX_BLOCKS={MAX_BLOCKS})")

# %%
class PageChunks(torch.utils.data.Dataset):
    def __init__(self, pages):
        self.pages = pages
        self.items = [(i, s, e) for i, p in enumerate(pages) for s, e in p["chunks"]]

    def __len__(self):
        return len(self.items)

    def encode_text(self, k):
        i, s, e = self.items[k]
        p = self.pages[i]
        labels = [int(x) if x >= 0 else -100 for x in p["labels"][s:e]]
        return tok(p["words"][s:e], boxes=p["boxes"][s:e].tolist(), word_labels=labels, truncation=True,
                   max_length=MAX_LEN, padding="max_length", return_tensors="pt")

    def __getitem__(self, k):
        i, s, e = self.items[k]
        p = self.pages[i]
        enc = self.encode_text(k)
        feats = np.zeros((MAX_LEN, 6), dtype=np.int64)  # 0 = special / padding
        block_index = np.full(MAX_LEN, -1, dtype=np.int64)  # token -> local block slot (-1 = none)
        block_boxes = np.zeros((MAX_BLOCKS, 4), dtype=np.float32)
        block_labels = np.full(MAX_BLOCKS, -100, dtype=np.int64)
        local = {}
        for t, w in enumerate(enc.word_ids()):
            if w is None:
                continue
            feats[t, :5] = p["feats"][s + w]
            feats[t, 5] = p["docpos"]
            bid = int(p["block_ids"][s + w])
            if bid not in local and len(local) < MAX_BLOCKS:
                local[bid] = len(local)
            block_index[t] = local.get(bid, -1)
        for bid, j in local.items():
            ws = np.arange(s, e)[p["block_ids"][s:e] == bid]
            bx = p["boxes"][ws]
            block_boxes[j] = [bx[:, 0].min(), bx[:, 1].min(), bx[:, 2].max(), bx[:, 3].max()]
            lab = p["labels"][ws]
            lab = lab[lab >= 0]
            if len(lab):
                block_labels[j] = np.bincount(lab).argmax()
        img = Image.open(IMG_ROOT / p["image"])
        img.draft("RGB", (448, 448))  # fast JPEG decode at reduced size; model input is 224x224
        pix = processor.image_processor(img.convert("RGB"), return_tensors="pt")["pixel_values"]
        item = {key: v.squeeze(0) for key, v in enc.items()}
        item["pixel_values"] = pix.squeeze(0)
        item["style_ids"] = torch.from_numpy(feats)
        item["block_index"] = torch.from_numpy(block_index)
        item["block_boxes"] = torch.from_numpy(block_boxes / 1000.0)
        item["block_labels"] = torch.from_numpy(block_labels)
        return item


ds = {s: PageChunks(ps) for s, ps in pages.items()}
print({s: len(d) for s, d in ds.items()})

# %% [markdown]
# ## Model

# %%
# The eval-mode "fast path" of nn.TransformerEncoder mishandles our float attention-bias mask (returns NaN);
# use the regular implementation in both train and eval.
torch.backends.mha.set_fastpath_enabled(False)


def focal_loss(logits, labels, gamma):
    keep = labels != -100
    if not keep.any():
        return logits.sum() * 0.0
    logp = F.log_softmax(logits[keep].float(), -1)
    logp_t = logp.gather(1, labels[keep][:, None]).squeeze(1)
    if gamma <= 0:
        return -logp_t.mean()
    return (-(1 - logp_t.exp()) ** gamma * logp_t).mean()


class BlockContextHead(nn.Module):
    """Pool token states per PDF block, let blocks attend to each other with a 2D-distance bias, classify blocks.

    Block logits are added to the token logits of every token in the block. The output layer is
    zero-initialised, so at the start of training the model equals the plain token classifier (B2).
    """

    def __init__(self, hidden, num_labels, n_layers=2, n_heads=8, ff=1024, dropout=0.1):
        super().__init__()
        self.n_heads = n_heads
        self.box_proj = nn.Linear(4, hidden)
        layer = nn.TransformerEncoderLayer(hidden, n_heads, ff, dropout, batch_first=True, norm_first=True)
        self.encoder = nn.TransformerEncoder(layer, n_layers, enable_nested_tensor=False)
        self.dist_scale = nn.Parameter(torch.zeros(n_heads))  # per-head weight of -distance in attention
        self.norm = nn.LayerNorm(hidden)
        self.out = nn.Linear(hidden, num_labels)

    def forward(self, seq, block_index, block_boxes):
        B, L, H = seq.shape
        NB = block_boxes.shape[1]
        onehot = (block_index[:, None, :] == torch.arange(NB, device=seq.device)[None, :, None]).to(seq.dtype)
        count = onehot.sum(-1, keepdim=True)                                  # (B, NB, 1)
        valid = count.squeeze(-1) > 0                                         # (B, NB)
        x = onehot @ seq / count.clamp(min=1)                                 # mean of token states per block
        x = x + self.box_proj(block_boxes.to(seq.dtype))
        cx = (block_boxes[..., 0] + block_boxes[..., 2]) / 2
        cy = (block_boxes[..., 1] + block_boxes[..., 3]) / 2
        dist = torch.sqrt((cx[:, :, None] - cx[:, None, :]) ** 2 + (cy[:, :, None] - cy[:, None, :]) ** 2 + 1e-6)
        bias = -F.softplus(self.dist_scale)[None, :, None, None] * dist[:, None]   # (B, heads, NB, NB)
        bias = bias.masked_fill(~valid[:, None, None, :], -1e4)                    # never attend to empty slots
        x = self.encoder(x, mask=bias.reshape(B * self.n_heads, NB, NB).to(x.dtype))
        block_logits = self.out(self.norm(x))                                  # (B, NB, C)
        token_from_block = torch.einsum("bnl,bnc->blc", onehot, block_logits)  # 0 for tokens without a block
        return block_logits, token_from_block


class PGLayoutNet(LayoutLMv3ForTokenClassification):
    """LayoutLMv3 + zero-init style / graphic / doc-position embeddings + Block Context Head + focal loss."""

    def __init__(self, config):
        super().__init__(config)
        h = config.hidden_size
        self.size_emb = nn.Embedding(N_SIZE, h)
        self.bold_emb = nn.Embedding(3, h)
        self.italic_emb = nn.Embedding(3, h)
        self.font_emb = nn.Embedding(N_FONT, h)
        self.region_emb = nn.Embedding(N_REGION, h)
        self.docpos_emb = nn.Embedding(N_DOCPOS, h)
        self.block_head = BlockContextHead(h, config.num_labels)

    def reset_pg_embeddings(self):
        for emb in (self.size_emb, self.bold_emb, self.italic_emb, self.font_emb, self.region_emb, self.docpos_emb):
            nn.init.zeros_(emb.weight)
        nn.init.zeros_(self.block_head.out.weight)
        nn.init.zeros_(self.block_head.out.bias)

    def forward(self, input_ids=None, bbox=None, attention_mask=None, pixel_values=None, style_ids=None,
                block_index=None, block_boxes=None, block_labels=None, labels=None, **kw):
        cfg = self.config
        emb = self.layoutlmv3.embeddings
        inputs_embeds = emb.word_embeddings(input_ids)
        if style_ids is not None:
            if cfg.pg_use_style:
                inputs_embeds = inputs_embeds + self.size_emb(style_ids[..., 0]) + self.bold_emb(style_ids[..., 1]) \
                    + self.italic_emb(style_ids[..., 2]) + self.font_emb(style_ids[..., 3])
            if cfg.pg_use_graphic:
                inputs_embeds = inputs_embeds + self.region_emb(style_ids[..., 4])
            if cfg.pg_use_docpos:
                inputs_embeds = inputs_embeds + self.docpos_emb(style_ids[..., 5])
        position_ids = emb.create_position_ids_from_input_ids(input_ids, emb.padding_idx)
        out = self.layoutlmv3(inputs_embeds=inputs_embeds, position_ids=position_ids, bbox=bbox,
                              attention_mask=attention_mask, pixel_values=pixel_values)
        seq = out[0][:, :input_ids.shape[1]]  # text tokens come first, image patches after
        logits = self.classifier(self.dropout(seq))
        block_logits = None
        if cfg.pg_use_block_head and block_index is not None:
            block_logits, token_from_block = self.block_head(seq, block_index, block_boxes)
            logits = logits + token_from_block  # residual: token head + block context
        loss = None
        if labels is not None:
            loss = focal_loss(logits.view(-1, self.num_labels), labels.view(-1), cfg.pg_focal_gamma)
            if block_logits is not None and block_labels is not None:
                loss = loss + cfg.pg_block_loss_weight * focal_loss(
                    block_logits.reshape(-1, self.num_labels), block_labels.reshape(-1), cfg.pg_focal_gamma)
        return TokenClassifierOutput(loss=loss, logits=logits)


model = PGLayoutNet.from_pretrained(
    MODEL_ID, num_labels=len(CLASS_NAMES),
    id2label=dict(enumerate(CLASS_NAMES)), label2id={n: i for i, n in enumerate(CLASS_NAMES)},
)
model.reset_pg_embeddings()  # from_pretrained randomly initialised the new tables; start from B2's function
model.config.pg_use_style = VARIANT["use_style"]
model.config.pg_use_graphic = VARIANT["use_graphic"]
model.config.pg_focal_gamma = VARIANT["focal_gamma"]
model.config.pg_use_docpos = VARIANT["use_docpos"]
model.config.pg_use_block_head = VARIANT["use_block_head"]
model.config.pg_block_loss_weight = VARIANT["block_loss_weight"]
n_new = sum(p.numel() for m in (model.size_emb, model.bold_emb, model.italic_emb, model.font_emb, model.region_emb,
                                model.docpos_emb, model.block_head) for p in m.parameters())
print(f"parameters: {sum(p.numel() for p in model.parameters()) / 1e6:.1f} M (new: {n_new / 1e3:.1f} K)")

# %% [markdown]
# ## Metrics (identical to B2): per-class token F1, macro-F1 over the 11 non-`ignore` classes

# %%
def f1_report(y_true, y_pred):
    rep = {}
    for c, name in enumerate(CLASS_NAMES):
        tp = int(((y_pred == c) & (y_true == c)).sum())
        fp = int(((y_pred == c) & (y_true != c)).sum())
        fn = int(((y_pred != c) & (y_true == c)).sum())
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        rep[name] = {"precision": p, "recall": r, "f1": 2 * p * r / (p + r) if p + r else 0.0, "support": tp + fn}
    rep["macro_f1"] = float(np.mean([rep[n]["f1"] for i, n in enumerate(CLASS_NAMES) if i != IGNORE_ID]))
    rep["accuracy"] = float((y_true == y_pred).mean())
    return rep


def preprocess_logits_for_metrics(logits, labels):
    return logits.argmax(-1)


def compute_metrics(ev):
    preds, labels = ev.predictions, ev.label_ids
    m = labels != -100
    rep = f1_report(labels[m], preds[m])
    return {"macro_f1": rep["macro_f1"], "accuracy": rep["accuracy"],
            **{f"f1_{n}": rep[n]["f1"] for n in CLASS_NAMES}}


class TimeLimit(TrainerCallback):
    """Stop (and save/evaluate) before Kaggle's 12 h session limit."""

    def __init__(self, hours):
        self.deadline = time.time() + hours * 3600

    def on_step_end(self, args, state, control, **kw):
        if time.time() > self.deadline:
            control.should_training_stop = True
            control.should_evaluate = True
            control.should_save = True
        return control


class ProgressLog(TrainerCallback):
    """Plain progress lines in the Kaggle log (one per 200 steps and one per evaluation)."""

    def __init__(self):
        self.t0 = time.time()

    def on_log(self, args, state, control, logs=None, **kw):
        logs = logs or {}
        el = (time.time() - self.t0) / 60
        if "eval_macro_f1" in logs:
            print(f"[PROGRESS] {el:7.1f} min | epoch {state.epoch:.2f} | val_loss {logs['eval_loss']:.4f} | "
                  f"val_macro_f1 {logs['eval_macro_f1']:.4f} | val_acc {logs['eval_accuracy']:.4f}", flush=True)
        elif "loss" in logs and state.global_step % 200 == 0:
            print(f"[PROGRESS] {el:7.1f} min | step {state.global_step}/{state.max_steps} | "
                  f"epoch {state.epoch:.2f} | loss {logs['loss']:.4f} | lr {logs.get('learning_rate', 0):.2e}",
                  flush=True)

# %% [markdown]
# ## Train (same protocol as B1/B2)

# %%
n_gpu = max(torch.cuda.device_count(), 1)
bs = PROTOCOL["global_batch_size"] // n_gpu
epochs = PROTOCOL["max_epochs"]
steps_per_epoch = int(np.ceil(len(ds["train"]) / (bs * n_gpu)))
args = TrainingArguments(
    output_dir=str(OUT / "checkpoints"),
    per_device_train_batch_size=bs, per_device_eval_batch_size=16,
    optim="adamw_torch", learning_rate=PROTOCOL["learning_rate"], weight_decay=PROTOCOL["weight_decay"],
    num_train_epochs=epochs, lr_scheduler_type=PROTOCOL["lr_schedule"],
    warmup_steps=int(PROTOCOL["warmup_fraction"] * steps_per_epoch * epochs),
    fp16=torch.cuda.is_available(),
    eval_strategy="epoch", save_strategy="epoch", save_total_limit=1,
    load_best_model_at_end=True, metric_for_best_model="macro_f1", greater_is_better=True,
    logging_steps=50, dataloader_num_workers=0 if SMOKE else 4, report_to="none", seed=SEED,
    remove_unused_columns=False, disable_tqdm=True,
    label_names=["labels"],  # forward() also takes block_labels; without this Trainer treats both as targets
    max_steps=2 if SMOKE else -1,
)
trainer = Trainer(
    model=model, args=args, train_dataset=ds["train"], eval_dataset=ds["val"],
    compute_metrics=compute_metrics, preprocess_logits_for_metrics=preprocess_logits_for_metrics,
    callbacks=[TimeLimit(TIME_LIMIT_H), ProgressLog(),
               EarlyStoppingCallback(early_stopping_patience=PROTOCOL["early_stopping_patience"])],
)
OUT.mkdir(parents=True, exist_ok=True)
json.dump({**PROTOCOL, **VARIANT, "per_device_batch": bs, "n_gpu": n_gpu, "steps_per_epoch": steps_per_epoch,
           "model": MODEL_ID, "size_edges": SIZE_EDGES, "region_edges": REGION_EDGES, "font_groups": FONT_GROUPS,
           "docpos": DOCPOS, "max_blocks": MAX_BLOCKS},
          open(WORK / f"{NAME}_config.json", "w"), indent=2)
print(f"[PROGRESS] start training: {steps_per_epoch} steps/epoch, up to {epochs} epochs", flush=True)
t0 = time.time()
trainer.train()
train_hours = (time.time() - t0) / 3600
trainer.save_model(str(OUT / "final"))
processor.save_pretrained(str(OUT / "final"))
json.dump(trainer.state.log_history, open(OUT / "log_history.json", "w"), indent=2)
print(f"[PROGRESS] trained in {train_hours:.2f} h, best val macro-F1 {trainer.state.best_metric:.4f}", flush=True)

# %% [markdown]
# ## Word-level predictions for val/test (raw, and with the block vote)

# %%
def block_vote(pred, block_ids):
    out = pred.copy()
    for b in np.unique(block_ids):
        idx = np.where((block_ids == b) & (pred >= 0))[0]
        if len(idx):
            out[block_ids == b] = np.bincount(pred[idx]).argmax()
    return out


@torch.no_grad()
def predict_words(split, batch=32):
    d = ds[split]
    model = trainer.model.module if hasattr(trainer.model, "module") else trainer.model
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model.eval().to(dev)
    loader = torch.utils.data.DataLoader(d, batch_size=batch, num_workers=0 if SMOKE else 4)
    probs_all = []
    t0 = time.time()
    for b in loader:
        b = {k: v.to(dev) for k, v in b.items() if k != "labels"}
        with torch.autocast(dev, dtype=torch.float16, enabled=dev == "cuda"):
            logits = model(**b).logits
        probs_all.append(torch.softmax(logits.float(), -1).cpu().numpy())
    seconds = time.time() - t0
    probs_all = np.concatenate(probs_all)

    page_pred = {i: np.full(len(p["words"]), -1, dtype=np.int64) for i, p in enumerate(d.pages)}
    page_conf = {i: np.zeros(len(p["words"]), dtype=np.float32) for i, p in enumerate(d.pages)}
    for k, (i, s, e) in enumerate(d.items):
        seen = set()
        for t, w in enumerate(d.encode_text(k).word_ids()):
            if w is None or w in seen:
                continue
            seen.add(w)
            page_pred[i][s + w] = int(probs_all[k, t].argmax())
            page_conf[i][s + w] = float(probs_all[k, t].max())

    reports = {}
    for mode in ("raw", "block_vote"):
        y_true, y_pred = [], []
        with gzip.open(WORK / f"{NAME}_{split}_{mode}_predictions.jsonl.gz", "wt", encoding="utf-8") as f:
            for i, p in enumerate(d.pages):
                pred = page_pred[i] if mode == "raw" else block_vote(page_pred[i], p["block_ids"])
                f.write(json.dumps({"id": p["id"], "pred": pred.tolist(),
                                    "conf": np.round(page_conf[i], 4).tolist()}) + "\n")
                m = (p["labels"] >= 0) & (pred >= 0)
                y_true.append(p["labels"][m])
                y_pred.append(pred[m])
        reports[mode] = f1_report(np.concatenate(y_true), np.concatenate(y_pred))
    reports["seconds_per_page"] = seconds / len(d.pages)
    return reports


summary = {"variant": VARIANT, "model": MODEL_ID, "train_hours": train_hours, "epochs_done": trainer.state.epoch,
           "best_val_macro_f1": trainer.state.best_metric}
for split in ("val", "test"):
    summary[split] = predict_words(split)
    print(f"[PROGRESS] {split} word macro-F1 raw {summary[split]['raw']['macro_f1']:.4f} | "
          f"block vote {summary[split]['block_vote']['macro_f1']:.4f}", flush=True)
json.dump(summary, open(WORK / f"{NAME}_metrics.json", "w"), indent=2)

# Keep only the final model in the output (checkpoints hold optimizer state).
shutil.rmtree(OUT / "checkpoints", ignore_errors=True)
print(sorted(p.name for p in WORK.iterdir()))
