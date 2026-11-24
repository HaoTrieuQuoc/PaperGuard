# Model 2 (Consistency): AI Field Tagger v2.
# Improvements over v1 (all strictly from hand_dev train split; val only for checkpoint selection; test NEVER loaded):
#   1. Whole-word BIO alignment during training & eval (first subword gets BIO tag, continuation subwords = -100)
#      -> eliminates mid-word chopping (IoU -> U, SGD -> S, 0.06K -> . / K, 10-4 -> 10).
#   2. In-domain Entity-Swap Augmentation (built strictly from train.jsonl entity pools):
#      swaps METRIC / DATASET / MODEL spans with other in-train entities so SciBERT learns sentence context
#      instead of memorizing frequent names (directly boosts unseen METRIC & DATASET recall/precision).
#   3. Balanced epoch sampling: all positive sentences + augmented METRIC/VALUE/HPARAM/DATASET sentences
#      + downsampled O-only sentences (63.6% -> ~24%), plus mild inverse-power class weights.
#   4. Mixed precision (fp16) + cosine LR schedule + selection by 0.5 * exact_f1 + 0.5 * macro_exact_f1 on val.
#
# Input: dataset quchotriu/fieldtagger-v1 (train.jsonl = hand_dev, 139 papers; select.jsonl = hand_val, 20 papers).
# Output: /kaggle/working/fieldtagger_v2/model (+ fieldtagger_config.json) and log.json.
import glob, json, math, os, random, re, time
from collections import Counter, defaultdict
import numpy as np
import torch
from torch import nn
from transformers import AutoModelForTokenClassification, AutoTokenizer, get_cosine_schedule_with_warmup

TYPES = ("DATASET", "MODEL", "METRIC", "STAGE", "OPTIMIZER", "HPARAM_NAME", "HPARAM_VALUE", "VALUE")
AUG_TYPES = {"METRIC", "VALUE", "HPARAM_NAME", "HPARAM_VALUE", "OPTIMIZER", "DATASET"}
SWAP_TYPES = {"METRIC", "DATASET", "MODEL", "OPTIMIZER"}
LABELS = ["O"] + [f"{p}-{t}" for t in TYPES for p in ("B", "I")]
L2I = {l: i for i, l in enumerate(LABELS)}
BASE = os.environ.get("BASE", "allenai/scibert_scivocab_cased")
EPOCHS = int(os.environ.get("EPOCHS", 8))
LR = float(os.environ.get("LR", 3e-5))
BS = int(os.environ.get("BS", 16))
MAX_LEN = 320
SEED = int(os.environ.get("SEED", 7))

# Same whole-word tokenizer used in production (paperguard/consistency/fields/__init__.py)
WORD_RE = re.compile(
    r"\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][+-]?\d+|[−-]\d{1,2}|[KMBTkmb%])?"
    r"|[A-Za-z0-9α-ωΑ-Ωβλτμ]+(?:[@./_-][A-Za-z0-9α-ωΑ-Ωβλτμ]+)*"
    r"|[^\s]"
)

data_dir = os.environ.get("FT_DATA") or os.path.dirname(glob.glob("/kaggle/input/**/select.jsonl", recursive=True)[0])
load = lambda f: [json.loads(l) for l in open(os.path.join(data_dir, f), encoding="utf-8")]
train, select = load("train.jsonl"), load("select.jsonl")
if os.environ.get("FT_LIMIT"):
    train, select = train[:int(os.environ["FT_LIMIT"])], select[:int(os.environ["FT_LIMIT"])]
print({"train_raw": len(train), "select": len(select), "base": BASE, "epochs": EPOCHS}, flush=True)

random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
dev = "cuda" if torch.cuda.is_available() else "cpu"
use_amp = (dev == "cuda")
tok = AutoTokenizer.from_pretrained(BASE)

# Build in-domain entity pools strictly from train.jsonl (freq >= 2 to avoid noisy typos)
entity_counts = defaultdict(Counter)
for ex in train:
    t = ex["text"]
    for sp in ex["spans"]:
        if sp["label"] in SWAP_TYPES:
            val = t[sp["s"]:sp["e"]].strip()
            if 2 <= len(val) <= 32:
                entity_counts[sp["label"]][val] += 1
ENTITY_POOLS = {
    lab: [w for w, c in cnt.items() if c >= 2] or [w for w, _ in cnt.most_common(50)]
    for lab, cnt in entity_counts.items()
}
print("entity_pools:", {k: len(v) for k, v in ENTITY_POOLS.items()}, flush=True)


def augment_example(ex, rng: random.Random):
    """Entity-swap augmentation: replace METRIC/DATASET/MODEL/OPTIMIZER spans with other train-pool entities,
    recomputing exact character offsets so labels remain 100% aligned."""
    text = ex["text"]
    spans = sorted(ex["spans"], key=lambda x: x["s"])
    parts, new_spans = [], []
    cur = 0
    changed = False
    for sp in spans:
        if sp["s"] < cur:
            continue
        parts.append(text[cur:sp["s"]])
        orig = text[sp["s"]:sp["e"]]
        lab = sp["label"]
        rep = orig
        if lab in ENTITY_POOLS and ENTITY_POOLS[lab] and rng.random() < 0.65:
            cand = rng.choice(ENTITY_POOLS[lab])
            if cand != orig:
                rep = cand
                changed = True
        new_s = sum(len(p) for p in parts)
        parts.append(rep)
        new_spans.append({"s": new_s, "e": new_s + len(rep), "label": lab})
        cur = sp["e"]
    parts.append(text[cur:])
    if not changed:
        return None
    return {"text": "".join(parts), "spans": new_spans}


def encode(ex):
    text = ex["text"]
    words = [(m.start(), m.end()) for m in WORD_RE.finditer(text)]
    enc = tok(text, truncation=True, max_length=MAX_LEN, return_offsets_mapping=True)
    offs = enc["offset_mapping"]

    first_sub = {}
    wi = 0
    for ti, (a, b) in enumerate(offs):
        if a == b:
            continue
        while wi < len(words) and words[wi][1] <= a:
            wi += 1
        if wi < len(words) and words[wi][0] < b and a < words[wi][1] and wi not in first_sub:
            first_sub[wi] = ti

    labs = [-100] * len(offs)
    prev_hit = None
    for wi, (ws, we) in enumerate(words):
        ti = first_sub.get(wi)
        if ti is None:
            prev_hit = None
            continue
        hit = next((sp for sp in ex["spans"] if sp["s"] < we and ws < sp["e"]), None)
        if hit is None:
            labs[ti] = L2I["O"]
            prev_hit = None
        else:
            labs[ti] = L2I[("I-" if prev_hit is hit else "B-") + hit["label"]]
            prev_hit = hit

    return {
        "input_ids": enc["input_ids"], "attention_mask": enc["attention_mask"],
        "labels": labs, "offsets": offs, "text": text,
    }


tr_pos_raw = [x for x in train if x["spans"]]
tr_aug_src = [x for x in tr_pos_raw if any(sp["label"] in AUG_TYPES for sp in x["spans"])]
tr_neg_raw = [x for x in train if not x["spans"]]

tr_pos = [encode(x) for x in tr_pos_raw]
tr_neg = [encode(x) for x in tr_neg_raw]
se = [encode(x) for x in select]
print({"pos": len(tr_pos), "aug_src": len(tr_aug_src), "neg": len(tr_neg)}, flush=True)

# Mild class weights computed on positive + sampled negative tokens
freq = Counter(l for x in (tr_pos + tr_neg[:5000]) for l in x["labels"] if l >= 0)
max_ent = max(freq[i] for i in range(1, len(LABELS)))
weights = torch.ones(len(LABELS), dtype=torch.float32)
weights[0] = 0.6  # O class (gentle downweight to preserve precision while boosting rare recall)
for i in range(1, len(LABELS)):
    weights[i] = min(2.5, (max_ent / max(freq[i], 1)) ** 0.30)
print("class_weights:", {LABELS[i]: round(float(weights[i]), 2) for i in range(len(LABELS))}, flush=True)
loss_fn = nn.CrossEntropyLoss(weight=weights.to(dev), ignore_index=-100)


def make_epoch_train(ep: int):
    rng = random.Random(SEED + ep * 101)
    neg_sample = rng.sample(tr_neg, min(len(tr_neg), 5000))
    aug_rows = []
    for ex in tr_aug_src:
        a = augment_example(ex, rng)
        if a is not None:
            aug_rows.append(encode(a))
    rows = tr_pos + aug_rows + neg_sample
    rng.shuffle(rows)
    return rows


def batches(rows, shuffle):
    idx = list(range(len(rows)))
    if shuffle:
        random.shuffle(idx)
    for i in range(0, len(idx), BS):
        b = [rows[j] for j in idx[i:i + BS]]
        n = max(len(x["input_ids"]) for x in b)
        pad = lambda k, v: torch.tensor([x[k] + [v] * (n - len(x[k])) for x in b])
        yield idx[i:i + BS], {"input_ids": pad("input_ids", tok.pad_token_id),
                              "attention_mask": pad("attention_mask", 0),
                              "labels": pad("labels", -100)}


def decode_whole_words(text, offs, pred):
    words = [(m.start(), m.end()) for m in WORD_RE.finditer(text)]
    if not words:
        return []
    first_pred = [None] * len(words)
    wi = 0
    for (a, b), q in zip(offs, pred):
        if a == b:
            continue
        while wi < len(words) and words[wi][1] <= a:
            wi += 1
        if wi < len(words) and words[wi][0] < b and a < words[wi][1] and first_pred[wi] is None:
            first_pred[wi] = q
    res, cur = [], None
    for (ws, we), q in zip(words, first_pred):
        if q is None or LABELS[q] == "O":
            cur = None
            continue
        pre, t = LABELS[q].split("-", 1)
        if pre == "B" or cur is None or cur[0] != t:
            cur = [t, ws, we]
            res.append(cur)
        else:
            cur[2] = we
    return [tuple(x) for x in res]


def evaluate(model):
    model.eval()
    per = {t: [0, 0, 0, 0, 0, 0] for t in TYPES}
    with torch.no_grad():
        for idx, b in batches(se, False):
            with torch.amp.autocast("cuda", enabled=use_amp):
                logits = model(input_ids=b["input_ids"].to(dev),
                               attention_mask=b["attention_mask"].to(dev)).logits
            preds = logits.argmax(-1).cpu().tolist()
            for j, pr in zip(idx, preds):
                enc = se[j]
                pred = decode_whole_words(enc["text"], enc["offsets"], pr[:len(enc["offsets"])])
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
    exact_f1 = f1(*tot[:3])
    macro_f1 = round(sum(f1(*per[t][:3]) for t in TYPES) / len(TYPES), 4)
    return {
        "exact_f1": exact_f1,
        "exact_p": round(tot[0] / max(tot[0] + tot[1], 1), 4),
        "exact_r": round(tot[0] / max(tot[0] + tot[2], 1), 4),
        "overlap_f1": f1(*tot[3:]),
        "macro_exact_f1": macro_f1,
        "score": round(0.5 * exact_f1 + 0.5 * macro_f1, 4),
        "per_type_exact_f1": {t: f1(*per[t][:3]) for t in TYPES},
        "per_type_overlap_f1": {t: f1(*per[t][3:]) for t in TYPES},
    }


model = AutoModelForTokenClassification.from_pretrained(
    BASE, num_labels=len(LABELS), id2label=dict(enumerate(LABELS)), label2id=L2I
)
model.to(dev)
opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
est_epoch_size = len(tr_pos) + len(tr_aug_src) + min(len(tr_neg), 5000)
steps = EPOCHS * math.ceil(est_epoch_size / BS)
sched = get_cosine_schedule_with_warmup(opt, int(0.1 * steps), steps)
scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

out = os.environ.get("FT_OUT", "/kaggle/working/fieldtagger_v2")
os.makedirs(out, exist_ok=True)
log = {"base": BASE, "epochs": [], "est_epoch_size": est_epoch_size, "n_select": len(se), "lr": LR, "max_len": MAX_LEN}
best = -1.0

for ep in range(EPOCHS):
    model.train()
    t0, tot = time.time(), 0.0
    ep_rows = make_epoch_train(ep)
    for _, b in batches(ep_rows, False):
        opt.zero_grad(set_to_none=True)
        with torch.amp.autocast("cuda", enabled=use_amp):
            logits = model(input_ids=b["input_ids"].to(dev), attention_mask=b["attention_mask"].to(dev)).logits
            loss = loss_fn(logits.view(-1, len(LABELS)), b["labels"].to(dev).view(-1))
        scaler.scale(loss).backward()
        scaler.unscale_(opt)
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(opt)
        scaler.update()
        sched.step()
        tot += loss.item()
    m = evaluate(model)
    print(f"epoch {ep} n={len(ep_rows)} loss {tot:.3f} {time.time() - t0:.0f}s select {json.dumps(m)}", flush=True)
    log["epochs"].append({"epoch": ep, "n_rows": len(ep_rows), "loss": tot, "select": m})
    if m["score"] > best:
        best = m["score"]
        log["best_epoch"], log["best"] = ep, m
        model.save_pretrained(os.path.join(out, "model"))
        tok.save_pretrained(os.path.join(out, "model"))
        json.dump(
            {"labels": LABELS, "max_len": MAX_LEN, "base": BASE, "best_epoch": ep, "select": m,
             "whole_word": True,
             "source": "Kaggle kernel quchotriu/fieldtagger-train-v2, whole-word BIO + entity-swap aug + class-weighted + fp16"},
            open(os.path.join(out, "model", "fieldtagger_config.json"), "w"), indent=1,
        )
    json.dump(log, open(os.path.join(out, "log.json"), "w"), indent=1)
print("best epoch", log["best_epoch"], json.dumps(log["best"]), flush=True)
