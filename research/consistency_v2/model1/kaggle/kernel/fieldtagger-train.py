# Model 1: AI Field Tagger. SciBERT BIO token tagger for 8 field labels.
# Input: dataset quchotriu/fieldtagger-v1 (train.jsonl = hand_dev, 139 papers; select.jsonl = hand_val, 20 papers).
#        The 40 test papers are in no file: they are scored once, locally, after training.
# Output: /kaggle/working/fieldtagger/model (+ fieldtagger_config.json) and log.json. Epoch chosen on select exact span F1.
import glob, json, math, os, random, time
import numpy as np
import torch
from torch import nn
from transformers import AutoModelForTokenClassification, AutoTokenizer, get_linear_schedule_with_warmup

TYPES = ("DATASET", "MODEL", "METRIC", "STAGE", "OPTIMIZER", "HPARAM_NAME", "HPARAM_VALUE", "VALUE")
LABELS = ["O"] + [f"{p}-{t}" for t in TYPES for p in ("B", "I")]
L2I = {l: i for i, l in enumerate(LABELS)}
BASE = os.environ.get("BASE", "allenai/scibert_scivocab_cased")
EPOCHS, LR, BS, MAX_LEN, SEED = int(os.environ.get("EPOCHS", 8)), float(os.environ.get("LR", 3e-5)), 16, 320, 7

data_dir = os.environ.get("FT_DATA") or os.path.dirname(glob.glob("/kaggle/input/**/select.jsonl", recursive=True)[0])
load = lambda f: [json.loads(l) for l in open(os.path.join(data_dir, f), encoding="utf-8")]
train, select = load("train.jsonl"), load("select.jsonl")
if os.environ.get("FT_LIMIT"):
    train, select = train[:int(os.environ["FT_LIMIT"])], select[:int(os.environ["FT_LIMIT"])]
print({"train": len(train), "select": len(select), "base": BASE}, flush=True)
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
dev = "cuda" if torch.cuda.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained(BASE)


def encode(ex):
    enc = tok(ex["text"], truncation=True, max_length=MAX_LEN, return_offsets_mapping=True)
    labs, prev = [], None
    for a, b in enc["offset_mapping"]:
        if a == b:
            labs.append(-100); prev = None
            continue
        hit = next((sp for sp in ex["spans"] if sp["s"] <= a < sp["e"]), None)
        if hit is None:
            labs.append(L2I["O"]); prev = None
        else:
            labs.append(L2I[("I-" if prev is hit else "B-") + hit["label"]]); prev = hit
    return {"input_ids": enc["input_ids"], "attention_mask": enc["attention_mask"], "labels": labs,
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


def spans_of(offs, pred):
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
    return [tuple(x) for x in res]


def evaluate(model):
    model.eval()
    per = {t: [0, 0, 0, 0, 0, 0] for t in TYPES}  # exact tp fp fn, overlap tp fp fn
    with torch.no_grad():
        for idx, b in batches(se, False):
            logits = model(**{k: v.to(dev) for k, v in b.items() if k != "labels"}).logits.argmax(-1).cpu().tolist()
            for j, pr in zip(idx, logits):
                enc = se[j]
                pred = spans_of(enc["offsets"], pr[:len(enc["offsets"])])
                gold = [(s["label"], s["s"], s["e"]) for s in select[j]["spans"]]
                ov = lambda x, y: x[0] == y[0] and x[1] < y[2] and y[1] < x[2]
                for t in TYPES:
                    gt, pt = {g for g in gold if g[0] == t}, {p for p in pred if p[0] == t}
                    c = per[t]
                    c[0] += len(gt & pt); c[1] += len(pt - gt); c[2] += len(gt - pt)
                    c[3] += sum(any(ov(g, p) for p in pt) for g in gt)
                    c[4] += sum(not any(ov(g, p) for g in gt) for p in pt)
                    c[5] += sum(not any(ov(g, p) for p in pt) for g in gt)
    f1 = lambda a, b, c: round(2 * a / (2 * a + b + c), 4) if a else 0.0
    tot = [sum(per[t][i] for t in TYPES) for i in range(6)]
    return {"exact_f1": f1(*tot[:3]), "exact_p": round(tot[0] / max(tot[0] + tot[1], 1), 4),
            "exact_r": round(tot[0] / max(tot[0] + tot[2], 1), 4), "overlap_f1": f1(*tot[3:]),
            "macro_exact_f1": round(sum(f1(*per[t][:3]) for t in TYPES) / len(TYPES), 4),
            "per_type_exact_f1": {t: f1(*per[t][:3]) for t in TYPES},
            "per_type_overlap_f1": {t: f1(*per[t][3:]) for t in TYPES}}


model = AutoModelForTokenClassification.from_pretrained(BASE, num_labels=len(LABELS), id2label=dict(enumerate(LABELS)),
                                                        label2id=L2I)
model.to(dev)
opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
steps = EPOCHS * math.ceil(len(tr) / BS)
sched = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
out = os.environ.get("FT_OUT", "/kaggle/working/fieldtagger")
os.makedirs(out, exist_ok=True)
log = {"base": BASE, "epochs": [], "n_train": len(tr), "n_select": len(se), "lr": LR, "max_len": MAX_LEN}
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
    m = evaluate(model)
    print(f"epoch {ep} loss {tot:.3f} {time.time() - t0:.0f}s select {json.dumps(m)}", flush=True)
    log["epochs"].append({"epoch": ep, "loss": tot, "select": m})
    if m["exact_f1"] > best:
        best = m["exact_f1"]
        log["best_epoch"], log["best"] = ep, m
        model.save_pretrained(os.path.join(out, "model"))
        tok.save_pretrained(os.path.join(out, "model"))
        json.dump({"labels": LABELS, "max_len": MAX_LEN, "base": BASE, "best_epoch": ep, "select": m,
                   "source": "Kaggle kernel quchotriu/fieldtagger-train-v1, hand_dev (train) / hand_val (select)"},
                  open(os.path.join(out, "model", "fieldtagger_config.json"), "w"), indent=1)
    json.dump(log, open(os.path.join(out, "log.json"), "w"), indent=1)
print("best epoch", log["best_epoch"], json.dumps(log["best"]), flush=True)
