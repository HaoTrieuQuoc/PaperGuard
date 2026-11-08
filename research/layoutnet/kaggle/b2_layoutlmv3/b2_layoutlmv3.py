# %% [markdown]
# # PGLayoutNet baseline B2 — vanilla LayoutLMv3-base (word-level token classification)
#
# Inputs per page: page image + PDF words + word boxes (from `prepare_data.py`, dataset
# `quchotriu/paperguard-layout-data-v1`) and the page images from `mainhatthong/paper-guard-dataset`.
# Pages longer than 512 tokens are split into consecutive chunks (no cross-chunk context — this is
# the limitation PGLayoutNet's block context encoder addresses).
# Outputs per-word predictions for val/test for the shared block-level evaluator.

# %%
!pip install -q -U transformers accelerate

# %%
import glob
import gzip
import json
import os
import shutil
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from transformers import (EarlyStoppingCallback, LayoutLMv3ForTokenClassification, LayoutLMv3Processor, Trainer,
                          TrainerCallback, TrainingArguments, set_seed)

# Shared protocol (copy of research/layoutnet/configs/train_protocol.json) — identical across all models.
DEFAULT_PROTOCOL = {
    "version": 1, "seed": 42, "global_batch_size": 16, "max_epochs": 20, "early_stopping_patience": 5,
    "time_limit_hours": 10.0, "optimizer": "AdamW", "weight_decay": 0.01, "lr_schedule": "cosine",
    "warmup_fraction": 0.06, "mixed_precision": "fp16", "augmentation": "none",
    "model_selection": "best epoch on val", "learning_rate": 3e-05,
}
CONFIG_PATH = Path(os.environ.get("PG_CONFIG", Path(__file__).with_name("run_config.json")))
with open(CONFIG_PATH, encoding="utf-8") as f:
    RUN_CONFIG = json.load(f)
PROTOCOL = {**DEFAULT_PROTOCOL, **RUN_CONFIG.get("training", {})}
SEED = PROTOCOL["seed"]
set_seed(SEED)
# PG_* env vars allow a quick local smoke test outside Kaggle.
IMG_ROOT = Path(os.environ.get("PG_IMG_ROOT") or RUN_CONFIG["data"].get("image_root") or Path(glob.glob("/kaggle/input/**/data.yaml", recursive=True)[0]).parent)
DATA_ROOT = Path(os.environ.get("PG_DATA_ROOT") or RUN_CONFIG["data"].get("data_root") or Path(glob.glob("/kaggle/input/**/train.jsonl*", recursive=True)[0]).parent)
WORK = Path(os.environ.get("PG_WORK") or RUN_CONFIG["output"].get("work_dir", "/kaggle/working"))
SMOKE = int(os.environ.get("PG_SMOKE", "0"))  # >0: use only N pages per split and a few steps
OUT = WORK / RUN_CONFIG["output"].get("run_name", "b2_layoutlmv3")
CLASS_NAMES = json.load(open(DATA_ROOT / "labels.json"))
IGNORE_ID = CLASS_NAMES.index("ignore")
MODEL_ID = RUN_CONFIG["model"].get("id", "microsoft/layoutlmv3-base")
MAX_LEN = int(RUN_CONFIG["model"].get("max_length", 512))
TIME_LIMIT_H = PROTOCOL["time_limit_hours"]
print("images:", IMG_ROOT, "| data:", DATA_ROOT, "| GPUs:", torch.cuda.device_count())

processor = LayoutLMv3Processor.from_pretrained(MODEL_ID, apply_ocr=RUN_CONFIG["model"].get("apply_ocr", False))
tok = processor.tokenizer

# %% [markdown]
# ## Load pages, normalise boxes to 0–1000, chunk to ≤ 510 sub-tokens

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
            pages.append({"id": r["id"], "image": r["image"], "words": r["words"], "boxes": b,
                          "labels": np.asarray(r["word_labels"], dtype=np.int16)})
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

# %%
class PageChunks(torch.utils.data.Dataset):
    def __init__(self, pages):
        self.pages = pages
        self.items = [(i, s, e) for i, p in enumerate(pages) for s, e in p["chunks"]]

    def __len__(self):
        return len(self.items)

    def encode(self, k, with_image=True):
        i, s, e = self.items[k]
        p = self.pages[i]
        labels = [int(x) if x >= 0 else -100 for x in p["labels"][s:e]]
        kwargs = dict(boxes=p["boxes"][s:e].tolist(), word_labels=labels, truncation=True,
                      max_length=MAX_LEN, padding="max_length", return_tensors="pt")
        if not with_image:
            return tok(p["words"][s:e], **kwargs)
        img = Image.open(IMG_ROOT / p["image"])
        img.draft("RGB", (448, 448))  # fast JPEG decode at reduced size; model input is 224x224
        return processor(img.convert("RGB"), p["words"][s:e], **kwargs)

    def __getitem__(self, k):
        return {key: v.squeeze(0) for key, v in self.encode(k).items()}


ds = {s: PageChunks(ps) for s, ps in pages.items()}
print({s: len(d) for s, d in ds.items()})

# %% [markdown]
# ## Metrics: per-class token F1, macro-F1 over the 11 non-`ignore` classes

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

# %% [markdown]
# ## Train

# %%
model = LayoutLMv3ForTokenClassification.from_pretrained(
    MODEL_ID, num_labels=len(CLASS_NAMES),
    id2label=dict(enumerate(CLASS_NAMES)), label2id={n: i for i, n in enumerate(CLASS_NAMES)},
)
n_gpu = max(torch.cuda.device_count(), 1)
bs = PROTOCOL["global_batch_size"] // n_gpu
epochs = PROTOCOL["max_epochs"]
steps_per_epoch = int(np.ceil(len(ds["train"]) / (bs * n_gpu)))
args = TrainingArguments(
    output_dir=str(OUT / "checkpoints"),
    per_device_train_batch_size=bs, per_device_eval_batch_size=PROTOCOL["eval_batch_size"],
    optim=PROTOCOL["optimizer"], learning_rate=PROTOCOL["learning_rate"], weight_decay=PROTOCOL["weight_decay"],
    num_train_epochs=epochs, lr_scheduler_type=PROTOCOL["lr_scheduler_type"],
    warmup_steps=int(PROTOCOL["warmup_fraction"] * steps_per_epoch * epochs),
    fp16=torch.cuda.is_available() and PROTOCOL["mixed_precision"] == "fp16",
    eval_strategy="epoch", save_strategy="epoch", save_total_limit=1,
    load_best_model_at_end=True, metric_for_best_model="macro_f1", greater_is_better=True,
    logging_steps=PROTOCOL["logging_steps"], dataloader_num_workers=0 if SMOKE else PROTOCOL["dataloader_num_workers"], report_to="none", seed=SEED,
    remove_unused_columns=False,
    max_steps=2 if SMOKE else -1,
)
trainer = Trainer(
    model=model, args=args, train_dataset=ds["train"], eval_dataset=ds["val"],
    compute_metrics=compute_metrics, preprocess_logits_for_metrics=preprocess_logits_for_metrics,
    callbacks=[TimeLimit(TIME_LIMIT_H),
               EarlyStoppingCallback(early_stopping_patience=PROTOCOL["early_stopping_patience"])],
)
OUT.mkdir(parents=True, exist_ok=True)
json.dump({**PROTOCOL, "per_device_batch": bs, "n_gpu": n_gpu, "steps_per_epoch": steps_per_epoch,
           "model": MODEL_ID}, open(WORK / "b2_config.json", "w"), indent=2)
t0 = time.time()
trainer.train()
train_hours = (time.time() - t0) / 3600
trainer.save_model(str(OUT / "final"))
processor.save_pretrained(str(OUT / "final"))
json.dump(trainer.state.log_history, open(OUT / "log_history.json", "w"), indent=2)
print(f"trained in {train_hours:.2f} h")

# %% [markdown]
# ## Word-level predictions (first sub-token of each word) for val/test

# %%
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
        for t, w in enumerate(d.encode(k, with_image=False).word_ids()):
            if w is None or w in seen:
                continue
            seen.add(w)
            page_pred[i][s + w] = int(probs_all[k, t].argmax())
            page_conf[i][s + w] = float(probs_all[k, t].max())

    y_true, y_pred = [], []
    with gzip.open(WORK / f"b2_{split}_predictions.jsonl.gz", "wt", encoding="utf-8") as f:
        for i, p in enumerate(d.pages):
            f.write(json.dumps({"id": p["id"], "pred": page_pred[i].tolist(),
                                "conf": np.round(page_conf[i], 4).tolist()}) + "\n")
            m = (p["labels"] >= 0) & (page_pred[i] >= 0)
            y_true.append(p["labels"][m])
            y_pred.append(page_pred[i][m])
    rep = f1_report(np.concatenate(y_true), np.concatenate(y_pred))
    rep["seconds_per_page"] = seconds / len(d.pages)
    return rep


summary = {"model": MODEL_ID, "train_hours": train_hours, "epochs_done": trainer.state.epoch,
           "best_val_macro_f1": trainer.state.best_metric}
for split in ("val", "test"):
    summary[split] = predict_words(split)
    print(split, "word macro-F1 (no ignore):", round(summary[split]["macro_f1"], 4))
json.dump(summary, open(WORK / "b2_metrics.json", "w"), indent=2)

# Keep only the final model in the output (checkpoints hold optimizer state, ~1.5 GB each).
shutil.rmtree(OUT / "checkpoints", ignore_errors=True)
print(sorted(p.name for p in WORK.iterdir()))
