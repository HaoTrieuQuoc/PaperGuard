"""Regex labels for OPTIMIZER, HPARAM_NAME / HPARAM_VALUE, SPLIT and STAGE (silver, hand-corrected later).

    find(text) -> [(start, end, label)]   non-overlapping, SPLIT before STAGE so "training set" is not a stage
"""
from __future__ import annotations

import re

CITE = re.compile(r"\[(?:CITE|[\d,\s–-]+)\]")
NUM = r"(?:\d+(?:[.,]\d+)?(?:\s*[×x]\s*10\s*[-−]?\s*\d+|e[-−]?\d+)?\s*[kKM]?)"

OPTIMIZER = re.compile(r"\b(AdamW|AdaBelief|Adafactor|Adagrad|AdaGrad|Adadelta|Adam|Nadam|RMSProp|RMSprop|SGD|"
                       r"LAMB|LARS|Lion|stochastic gradient descent)\b")

HP_NAMES = ["mini-batch size", "batch size", "base learning rate", "initial learning rate", "peak learning rate",
            "learning rate", "weight decay", "momentum", "dropout rate", "drop path rate", "stochastic depth",
            "dropout", "label smoothing", "warmup epochs", "warm-up epochs", "warmup steps", "warmup", "warm-up",
            "gradient clipping", "guidance scale", "temperature", "patch size", "embedding dimension",
            "hidden dimension", "number of heads", "number of layers", "LoRA rank", "mask ratio", "masking ratio",
            "decay rate", "EMA rate", "epochs", "iterations", "training steps", "steps"]
HP_RE = re.compile(r"\b(" + "|".join(re.escape(h) for h in HP_NAMES) + r")\b", re.I)
# value after the name: "learning rate of 0.001", "batch size 64", "weight decay is set to 0.05", "lr = 1e-4"
AFTER = re.compile(r"^(?:\s+\w+){0,2}?\s*(?:of|is|was|=|to|as|:)?\s*(?:set\s+to\s+|fixed\s+to\s+)?(" + NUM + r")")
# value before a count name: "for 100 epochs", "300k steps"
BEFORE = re.compile(r"(" + NUM + r")\s*$")
COUNT_NAMES = {"epochs", "iterations", "training steps", "steps", "warmup epochs", "warm-up epochs", "warmup steps"}
GREEK = re.compile(r"(?<![\w])([λαβγτησεδωμρ](?:_?\w{1,6})?)\s*=\s*(" + NUM + r")")
LR_ABBR = re.compile(r"\b(lr)\s*=\s*(" + NUM + r")", re.I)
SCHEDULE = re.compile(r"\b(cosine|linear|step|exponential|polynomial)\b(?=\s+(?:learning\s+rate\s+)?(?:decay|schedul|annealing))", re.I)

SPLIT = re.compile(r"\b((?:training|train|validation|val|test|testing|dev|held-out|evaluation)\s+(?:sets?|splits?)|"
                   r"test-dev|test-std|minival|val20\d\d|train20\d\d|test20\d\d|testA|testB)\b", re.I)
STAGE = re.compile(r"\b(pre-?train(?:ing|ed)?|fine-?tun(?:e|ed|ing)|finetun(?:e|ed|ing)|linear[- ]prob(?:e|ing)|"
                   r"(?:first|second|third|final)\s+stage|stage[- ](?:1|2|3|one|two|I{1,3})|"
                   r"distillation\s+stage|warm-?up\s+stage)\b", re.I)
STAGE_VERB = re.compile(r"\b(trained|train|trains|training)\b(?=\s+(?:for|on|with|our|the|a|an|all|it|them|each|using|"
                        r"from|this|these|its)\b)", re.I)
STAGE_WORD = re.compile(r"\b(inference|instruction[- ]tuning|prompt[- ]tuning|training\s+stages?|training\s+phase|"
                        r"testing\s+phase)\b", re.I)
SYMBOL = re.compile(r"(?<![\w.=])([A-Za-z]{1,2}\d?(?:_\w{1,4})?)\s*=\s*(?:[A-Za-z]{1,2}\d?\s*=\s*)?(" + NUM + r")(?![\w.])")
STAGE_PHRASE = re.compile(r"\b(?:during|at|for|in)\s+(training|inference|testing|test time)\b", re.I)


def find(text: str) -> list[tuple[int, int, str]]:
    clean = CITE.sub(lambda m: " " * len(m.group(0)), text)
    out: list[tuple[int, int, str]] = []

    def put(s, e, lab):
        if e > s and not any(a < e and s < b for a, b, _ in out):
            out.append((s, e, lab))

    for m in OPTIMIZER.finditer(clean):
        put(m.start(1), m.end(1), "OPTIMIZER")
    for m in GREEK.finditer(clean):
        put(m.start(1), m.end(1), "HPARAM_NAME"); put(m.start(2), m.end(2), "HPARAM_VALUE")
    for m in LR_ABBR.finditer(clean):
        put(m.start(1), m.end(1), "HPARAM_NAME"); put(m.start(2), m.end(2), "HPARAM_VALUE")
    for m in HP_RE.finditer(clean):
        name = m.group(1).lower()
        if name in COUNT_NAMES:
            b = BEFORE.search(clean[max(0, m.start() - 14):m.start()])
            if not b:
                continue                                   # "steps" / "epochs" without a count: not a setting
            off = max(0, m.start() - 14)
            put(m.start(1), m.end(1), "HPARAM_NAME"); put(off + b.start(1), off + b.end(1), "HPARAM_VALUE")
            continue
        put(m.start(1), m.end(1), "HPARAM_NAME")
        a = AFTER.match(clean[m.end():m.end() + 40])
        if a:
            put(m.end() + a.start(1), m.end() + a.end(1), "HPARAM_VALUE")
    for m in SCHEDULE.finditer(clean):
        put(m.start(1), m.end(1), "HPARAM_VALUE")
    for m in SPLIT.finditer(clean):                     # SPLIT is not a label any more: reserve the span so that
        put(m.start(1), m.end(1), "_SPLIT")              # "training set" is not read as a STAGE, then drop it
    for m in SYMBOL.finditer(clean):                    # "Nr=4", "K = 8", "p1=p2=2"; not loop indices / coordinates
        if m.group(1) in {"i", "j", "k", "t", "x", "y", "z", "n", "m", "s", "e", "d", "u", "v", "w"}:
            continue
        put(m.start(1), m.end(1), "HPARAM_NAME"); put(m.start(2), m.end(2), "HPARAM_VALUE")
        mid = re.match(r"\s*=\s*([A-Za-z]{1,2}\d?)\s*=", clean[m.end(1):])
        if mid:
            o = m.end(1) + mid.start(1)
            put(o, o + len(mid.group(1)), "HPARAM_NAME")
    for rx in (STAGE, STAGE_VERB, STAGE_PHRASE, STAGE_WORD):
        for m in rx.finditer(clean):
            put(m.start(1), m.end(1), "STAGE")
    # strip trailing spaces inside spans
    res = []
    for s, e, lab in out:
        t = text[s:e]
        e2 = s + len(t.rstrip())
        res.append((s, e2, lab))
    return sorted(x for x in res if x[2] != "_SPLIT")


if __name__ == "__main__":
    for t in ["We use the AdamW optimizer with an initial learning rate of 0.001 and a batch size of 64.",
              "The model was trained for 100 epochs using SGD with momentum 0.9 and weight decay 5e-4.",
              "We pre-train SEA-RAFT on TartanAir for 300k steps with learning rate 4 × 10-4.",
              "Results on the COCO validation set and test-dev are reported; we set λ=0.1 and τ = 0.07.",
              "During training, we use a cosine learning rate schedule with 5 warmup epochs."]:
        print([(t[s:e], lab) for s, e, lab in find(t)])
