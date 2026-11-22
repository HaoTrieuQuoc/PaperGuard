# P2: NumFrame tagger. Which MODEL / DATASET / METRIC / COND spans belong to the number marked <num> ... </num>.
# Input: dataset quchotriu/numframe-v1 (NumFrame_v1: train.jsonl = dev LaTeX pairs + TTG_v1 natural links,
#        select.jsonl = val LaTeX pairs). Test papers are in no file.
# Output: /kaggle/working/numframe/model (+ numframe_config.json, log.json). The epoch is chosen on select (span F1).
import glob, json, math, os, random, time
import numpy as np
import torch
from torch import nn
from transformers import AutoModelForTokenClassification, AutoTokenizer, get_linear_schedule_with_warmup

TYPES = ("MODEL", "DATASET", "METRIC", "COND")
LABELS = ["O"] + [f"{p}-{t}" for t in TYPES for p in ("B", "I")]
L2I = {l: i for i, l in enumerate(LABELS)}
MARKS = ["<num>", "</num>"]
BASE = os.environ.get("BASE", "allenai/scibert_scivocab_uncased")
EPOCHS, LR, BS, MAX_LEN, SEED = int(os.environ.get("EPOCHS", 20)), float(os.environ.get("LR", 3e-5)), 16, 256, 7

data_dir = os.environ.get("NF_DATA") or os.path.dirname(glob.glob("/kaggle/input/**/select.jsonl", recursive=True)[0])
load = lambda f: [json.loads(l) for l in open(os.path.join(data_dir, f), encoding="utf-8")]
train, select = load("train.jsonl"), load("select.jsonl")
if os.environ.get("NF_LIMIT"):
    train, select = train[:int(os.environ["NF_LIMIT"])], select[:int(os.environ["NF_LIMIT"])]
print({"train": len(train), "select": len(select), "base": BASE}, flush=True)
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
dev = "cuda" if torch.cuda.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained(BASE)
tok.add_special_tokens({"additional_special_tokens": MARKS})


def encode(ex):
    enc = tok(ex["text"], truncation=True, max_length=MAX_LEN, return_offsets_mapping=True)
    labs = []
    for a, b in enc["offset_mapping"]:
        lab = "O"
        if a < b:
            for sp in ex["spans"]:
                if sp["start"] <= a < sp["end"]:
                    lab = ("B-" if a == sp["start"] or not labs or labs[-1] == "O" or
                           not labs[-1].endswith(sp["type"]) else "I-") + sp["type"]
                    break
        labs.append(lab)
    # a span start inside a word piece: the first piece of the span is B
    return {"input_ids": enc["input_ids"], "attention_mask": enc["attention_mask"],
            "labels": [L2I[l] if a < b else -100 for l, (a, b) in zip(labs, enc["offset_mapping"])],
            "offsets": enc["offset_mapping"]}


tr, se = [encode(x) for x in train], [encode(x) for x in select]


def batches(rows, shuffle):
    idx = list(range(len(rows)))
    if shuffle:
        random.shuffle(idx)
    for i in range(0, len(idx), BS):
        b = [rows[j] for j in idx[i:i + BS]]
        n = max(len(x["input_ids"]) for x in b)
        pad = lambda k, v: torch.tensor([x[k] + [v] * (n - len(x[k])) for x in b])
        yield idx[i:i + BS], {"input_ids": pad("input_ids", tok.pad_token_id), "attention_mask": pad("attention_mask", 0),
                              "labels": pad("labels", -100)}


def spans_of(text, offs, pred):
    res, cur = [], None
    for (a, b), p in zip(offs, pred):
        lab = LABELS[p]
        if a == b or lab == "O":
            cur = None
            continue
        pre, t = lab.split("-", 1)
        if pre == "B" or cur is None or cur[0] != t:
            cur = [t, a, b]
            res.append(cur)
        else:
            cur[2] = b
    return [(t, a, b) for t, a, b in res if text[a:b] not in MARKS]


def evaluate(model):
    model.eval()
    tp = fp = fn = 0
    otp = ofp = ofn = 0
    per = {t: [0, 0, 0] for t in TYPES}
    with torch.no_grad():
        for idx, b in batches(se, False):
            logits = model(**{k: v.to(dev) for k, v in b.items() if k != "labels"}).logits.argmax(-1).cpu().tolist()
            for j, pr in zip(idx, logits):
                ex, enc = select[j], se[j]
                pred = spans_of(ex["text"], enc["offsets"], pr[:len(enc["offsets"])])
                gold = [(s["type"], s["start"], s["end"]) for s in ex["spans"]]
                gs, ps = set(gold), set(pred)
                tp += len(gs & ps); fp += len(ps - gs); fn += len(gs - ps)
                ov = lambda x, y: x[0] == y[0] and x[1] < y[2] and y[1] < x[2]
                otp += sum(any(ov(g, p) for p in pred) for g in gold)
                ofn += sum(not any(ov(g, p) for p in pred) for g in gold)
                ofp += sum(not any(ov(g, p) for g in gold) for p in pred)
                for t in TYPES:
                    gt, pt = [g for g in gold if g[0] == t], [p for p in pred if p[0] == t]
                    per[t][0] += sum(any(ov(g, p) for p in pt) for g in gt)
                    per[t][1] += sum(not any(ov(g, p) for g in gt) for p in pt)
                    per[t][2] += sum(not any(ov(g, p) for p in pt) for g in gt)
    f1 = lambda a, b, c: round(2 * a / (2 * a + b + c), 4) if a else 0.0
    return {"exact_f1": f1(tp, fp, fn), "overlap_f1": f1(otp, ofp, ofn),
            "overlap_p": round(otp / max(otp + ofp, 1), 4), "overlap_r": round(otp / max(otp + ofn, 1), 4),
            "per_type_overlap_f1": {t: f1(*v) for t, v in per.items()}}


model = AutoModelForTokenClassification.from_pretrained(BASE, num_labels=len(LABELS), id2label=dict(enumerate(LABELS)),
                                                        label2id=L2I)
model.resize_token_embeddings(len(tok))
model.to(dev)
opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
steps = EPOCHS * math.ceil(len(tr) / BS)
sched = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
out = os.environ.get("NF_OUT", "/kaggle/working/numframe")
os.makedirs(out, exist_ok=True)
log = {"base": BASE, "epochs": [], "n_train": len(tr), "n_select": len(se), "lr": LR}
best = -1
print("epoch -1 (untrained)", evaluate(model), flush=True)
for ep in range(EPOCHS):
    model.train()
    t0, tot = time.time(), 0.0
    for _, b in batches(tr, True):
        loss = model(**{k: v.to(dev) for k, v in b.items()}).loss
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step(); sched.step(); opt.zero_grad()
        tot += loss.item()
    m = evaluate(model)
    print(f"epoch {ep} loss {tot:.3f} {time.time() - t0:.0f}s select {m}", flush=True)
    log["epochs"].append({"epoch": ep, "loss": tot, "select": m})
    if m["overlap_f1"] > best:
        best = m["overlap_f1"]
        log["best_epoch"], log["best"] = ep, m
        model.save_pretrained(os.path.join(out, "model"))
        tok.save_pretrained(os.path.join(out, "model"))
        json.dump({"labels": LABELS, "max_len": MAX_LEN, "marks": MARKS, "base": BASE, "best_epoch": ep,
                   "select": m, "source": "Kaggle kernel quchotriu/numframe-tagger-v1, NumFrame_v1"},
                  open(os.path.join(out, "model", "numframe_config.json"), "w"), indent=1)
    json.dump(log, open(os.path.join(out, "log.json"), "w"), indent=1)
print("best epoch", log["best_epoch"], log["best"], flush=True)
