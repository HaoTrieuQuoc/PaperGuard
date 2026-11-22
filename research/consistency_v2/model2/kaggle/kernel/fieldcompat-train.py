# Model 2: Field Compatibility Checker. SciBERT sequence classifier over one field pair marked in its sentence.
# Input: dataset quchotriu/fieldcompat-v1 (train.jsonl = dev pairs, select.jsonl = val pairs; test papers in no file).
# Output: /kaggle/working/fieldcompat/model (+ fieldcompat_config.json), log.json. Epoch chosen on select macro F1.
import glob, json, math, os, random, time
import numpy as np
import torch
from torch import nn
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

LABELS = ["COMPATIBLE", "UNUSUAL", "INCOMPATIBLE", "UNKNOWN"]
TYPES = ["METRIC-VALUE", "HPARAM", "OPTIMIZER-HPARAM", "DATASET-METRIC"]
MARKS = ["<a>", "</a>", "<b>", "</b>"]
BASE = os.environ.get("BASE", "allenai/scibert_scivocab_cased")
EPOCHS, LR, BS, MAX_LEN, SEED = int(os.environ.get("EPOCHS", 6)), float(os.environ.get("LR", 3e-5)), 16, 160, 7

data_dir = os.environ.get("FC_DATA") or os.path.dirname(glob.glob("/kaggle/input/**/select.jsonl", recursive=True)[0])
load = lambda f: [json.loads(l) for l in open(os.path.join(data_dir, f), encoding="utf-8")]
train, select = load("train.jsonl"), load("select.jsonl")
if os.environ.get("FC_LIMIT"):
    train, select = train[:int(os.environ["FC_LIMIT"])], select[:int(os.environ["FC_LIMIT"])]
print({"train": len(train), "select": len(select), "base": BASE}, flush=True)
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
dev = "cuda" if torch.cuda.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained(BASE)
tok.add_special_tokens({"additional_special_tokens": MARKS})


def window(text, n=600):
    """keep the part of the sentence around the markers"""
    i, j = text.find("<"), text.rfind(">")
    s = max(0, min(i - 200, len(text) - n))
    return text[s:max(j + 200, s + n)]


def encode(ex):
    enc = tok(ex["type"] + " : " + ex["a"] + " | " + ex["b"], window(ex["text"]), truncation="only_second",
              max_length=MAX_LEN)
    return {"input_ids": enc["input_ids"], "attention_mask": enc["attention_mask"],
            **({"token_type_ids": enc["token_type_ids"]} if "token_type_ids" in enc else {}),
            "labels": LABELS.index(ex["label"])}


tr, se = [encode(x) for x in train], [encode(x) for x in select]


def batches(rows, shuffle):
    idx = list(range(len(rows)))
    if shuffle:
        random.shuffle(idx)
    for i in range(0, len(idx), BS):
        b = [rows[j] for j in idx[i:i + BS]]
        n = max(len(x["input_ids"]) for x in b)
        pad = lambda k, v: torch.tensor([x[k] + [v] * (n - len(x[k])) for x in b])
        out = {"input_ids": pad("input_ids", tok.pad_token_id), "attention_mask": pad("attention_mask", 0),
               "labels": torch.tensor([x["labels"] for x in b])}
        if "token_type_ids" in b[0]:
            out["token_type_ids"] = pad("token_type_ids", 0)
        yield idx[i:i + BS], out


def evaluate(model):
    model.eval()
    pred = [0] * len(se)
    with torch.no_grad():
        for idx, b in batches(se, False):
            p = model(**{k: v.to(dev) for k, v in b.items() if k != "labels"}).logits.argmax(-1).cpu().tolist()
            for j, q in zip(idx, p):
                pred[j] = q
    gold = [x["labels"] for x in se]
    f1s = {}
    for c, name in enumerate(LABELS):
        tp = sum(p == c and g == c for p, g in zip(pred, gold))
        fp = sum(p == c and g != c for p, g in zip(pred, gold))
        fn = sum(p != c and g == c for p, g in zip(pred, gold))
        f1s[name] = round(2 * tp / (2 * tp + fp + fn), 4) if tp else 0.0
    present = [l for l in LABELS if any(g == LABELS.index(l) for g in gold)]
    per_type = {}
    for t in TYPES:
        ix = [i for i, x in enumerate(select) if x["type"] == t]
        if ix:
            per_type[t] = round(sum(pred[i] == gold[i] for i in ix) / len(ix), 4)
    return {"acc": round(sum(p == g for p, g in zip(pred, gold)) / len(gold), 4),
            "macro_f1": round(sum(f1s[l] for l in present) / len(present), 4), "per_label_f1": f1s,
            "per_type_acc": per_type}, pred


model = AutoModelForSequenceClassification.from_pretrained(BASE, num_labels=len(LABELS),
                                                           id2label=dict(enumerate(LABELS)),
                                                           label2id={l: i for i, l in enumerate(LABELS)})
model.resize_token_embeddings(len(tok))
model.to(dev)
opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
steps = EPOCHS * math.ceil(len(tr) / BS)
sched = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
out = os.environ.get("FC_OUT", "/kaggle/working/fieldcompat")
os.makedirs(out, exist_ok=True)
log = {"base": BASE, "epochs": [], "n_train": len(tr), "n_select": len(se), "lr": LR}
best = -1
for ep in range(EPOCHS):
    model.train()
    t0, tot = time.time(), 0.0
    for _, b in batches(tr, True):
        loss = model(**{k: v.to(dev) for k, v in b.items()}).loss
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step(); sched.step(); opt.zero_grad()
        tot += loss.item()
    m, pred = evaluate(model)
    print(f"epoch {ep} loss {tot:.3f} {time.time() - t0:.0f}s select {json.dumps(m)}", flush=True)
    log["epochs"].append({"epoch": ep, "loss": tot, "select": m})
    if m["macro_f1"] > best:
        best = m["macro_f1"]
        log["best_epoch"], log["best"] = ep, m
        model.save_pretrained(os.path.join(out, "model"))
        tok.save_pretrained(os.path.join(out, "model"))
        json.dump({"labels": LABELS, "max_len": MAX_LEN, "marks": MARKS, "base": BASE, "best_epoch": ep, "select": m,
                   "source": "Kaggle kernel quchotriu/fieldcompat-train-v1, dev pairs (train) / val pairs (select)"},
                  open(os.path.join(out, "model", "fieldcompat_config.json"), "w"), indent=1)
        with open(os.path.join(out, "select_pred.jsonl"), "w", encoding="utf-8") as f:
            for x, p in zip(select, pred):
                f.write(json.dumps({**x, "pred": LABELS[p]}, ensure_ascii=False) + "\n")
    json.dump(log, open(os.path.join(out, "log.json"), "w"), indent=1)
print("best epoch", log["best_epoch"], json.dumps(log["best"]), flush=True)
