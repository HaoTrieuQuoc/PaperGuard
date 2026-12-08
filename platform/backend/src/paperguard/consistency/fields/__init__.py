"""Consistency v2: AI Field Tagger (Model 2) + Field Compatibility Checker (Model 3).

Ported from research/consistency_v2 (pipeline.py, model1/hybrid.py, model2/build_pairs.py).

  sentences --Model 2--> field spans (DATASET, MODEL, METRIC, STAGE, OPTIMIZER, HPARAM_NAME, HPARAM_VALUE, VALUE)
            --linking--> field pairs inside one sentence (METRIC-VALUE, HPARAM, OPTIMIZER-HPARAM, DATASET-METRIC)
            --Model 3--> COMPATIBLE / UNUSUAL / INCOMPATIBLE / UNKNOWN per pair
  -> a field card per paper (absent field = NOT_MENTIONED) and findings (UNUSUAL / INCOMPATIBLE) with PDF evidence.

Models (git-ignored): backend/models/field_tagger and backend/models/field_compat, or the env variables
PAPERGUARD_FIELD_TAGGER_DIR / PAPERGUARD_FIELD_COMPAT_DIR. Without torch or the models, check_fields() returns
an "unavailable" report and the rest of the consistency module is unaffected.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path

from . import knowledge as K
from . import rules as R
from .explain import explain

SCHEMA = "pg-fieldcheck-1.3"
FIELDS = ("MODEL", "DATASET", "METRIC", "OPTIMIZER", "STAGE", "HPARAM_NAME", "HPARAM_VALUE", "VALUE")
FLAG = ("INCOMPATIBLE", "UNUSUAL")
SKIP_SECTIONS = ("references", "back")
_ROOT = Path(__file__).resolve().parents[4]          # platform/backend


def _dir(env: str, name: str, cfg_file: str) -> Path | None:
    d = os.environ.get(env)
    p = Path(d) if d else _ROOT / "models" / name
    return p if (p / cfg_file).exists() else None


# ------------------------------------------------------------------ Model 2 (FieldTagger)
# Pre-tokenize into whole lexical words before BIO decoding so WordPiece subwords
# (e.g. "Io"+"##U", "S"+"##GD", "0"+"."+"06"+"##K", "10"+"-"+"4") never produce chopped spans.
_WORD_RE = re.compile(
    r"\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][+-]?\d+|[−-]\d{1,2}|[KMBTkmb%])?"
    r"|[A-Za-z0-9α-ωΑ-Ωβλτμ]+(?:[@./_-][A-Za-z0-9α-ωΑ-Ωβλτμ]+)*"
    r"|[^\s]"
)


def _decode_whole_words(text: str, offsets: list[list[int]], pred: list[int], labels: list[str]) -> list[dict]:
    """Align WordPiece subword predictions to whole lexical words (first subword decides the word's BIO tag)."""
    words = [(m.start(), m.end()) for m in _WORD_RE.finditer(text)]
    if not words:
        return []
    first_pred: list[int | None] = [None] * len(words)
    wi = 0
    for (a, b), q in zip(offsets, pred):
        if a == b:
            continue
        while wi < len(words) and words[wi][1] <= a:
            wi += 1
        if wi < len(words) and words[wi][0] < b and a < words[wi][1] and first_pred[wi] is None:
            first_pred[wi] = q
    spans, cur = [], None
    for (ws, we), q in zip(words, first_pred):
        if q is None:
            cur = None
            continue
        lab = labels[q]
        if lab == "O":
            cur = None
            continue
        pre, t = lab.split("-", 1)
        if pre == "B" or cur is None or cur["label"] != t:
            cur = {"s": ws, "e": we, "label": t}
            spans.append(cur)
        else:
            cur["e"] = we
    return spans


def _combine(model_spans, rule_spans, cfg):
    """Per label: "model" keeps the model's spans, "rule" uses the regex spans instead, "union" adds regex spans
    that overlap no model span, "override" lets regex spans win (model/hybrid.py)."""
    ov = lambda a, b: a["s"] < b["e"] and b["s"] < a["e"]
    out = list(model_spans)
    for lab, st in cfg.items():
        rs = [r for r in rule_spans if r["label"] == lab]
        if st == "model" or not rs and st != "rule":
            continue
        if st == "rule":
            out = [m for m in out if m["label"] != lab]
            out += [r for r in rs if not any(ov(r, m) for m in out)]
        elif st == "union":
            out += [r for r in rs if not any(ov(r, m) for m in out)]
        elif st == "override":
            out = [m for m in out if not any(ov(m, r) for r in rs)] + rs
    return sorted(out, key=lambda x: (x["s"], x["e"]))


class FieldTagger:
    def __init__(self, model_dir: str | Path, device: str | None = None):
        import torch
        from transformers import AutoModelForTokenClassification, AutoTokenizer
        self.torch = torch
        d = Path(model_dir)
        cfg = json.loads((d / "fieldtagger_config.json").read_text(encoding="utf-8"))
        self.labels, self.max_len = cfg["labels"], int(cfg["max_len"])
        self.tok = AutoTokenizer.from_pretrained(d)
        self.model = AutoModelForTokenClassification.from_pretrained(d).eval()
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model.to(self.device)
        h = d / "hybrid_config.json"
        self.hybrid = json.loads(h.read_text(encoding="utf-8"))["config"] if h.exists() else {}

    def __call__(self, texts: list[str], bs: int = 32, whole_word: bool = True) -> list[list[dict]]:
        if not texts:
            return []
        order = sorted(range(len(texts)), key=lambda idx: len(texts[idx]), reverse=True)
        out: list[list[dict]] = [[] for _ in range(len(texts))]
        use_bf16 = self.device == "cpu" and bool(
            getattr(self.torch.cpu, "_is_avx512_bf16_supported", lambda: False)()
        )
        for i in range(0, len(order), bs):
            batch_idx = order[i:i + bs]
            chunk = [texts[j] for j in batch_idx]
            enc = self.tok(chunk, truncation=True, max_length=self.max_len, padding=True,
                           return_offsets_mapping=True, return_tensors="pt")
            offs = enc.pop("offset_mapping").tolist()
            with self.torch.inference_mode(), self.torch.amp.autocast("cpu", dtype=self.torch.bfloat16, enabled=use_bf16):
                pred = self.model(**{k: v.to(self.device) for k, v in enc.items()}).logits.float().argmax(-1).cpu().tolist()
            for orig_j, text, o, p in zip(batch_idx, chunk, offs, pred):
                if whole_word:
                    spans = _decode_whole_words(text, o, p, self.labels)
                else:
                    spans, cur = [], None
                    for (a, b), q in zip(o, p):
                        lab = self.labels[q]
                        if a == b or lab == "O":
                            cur = None
                            continue
                        pre, t = lab.split("-", 1)
                        if pre == "B" or cur is None or cur["label"] != t:
                            cur = {"s": a, "e": b, "label": t}
                            spans.append(cur)
                        else:
                            cur["e"] = b
                if self.hybrid:
                    rule = [{"s": s, "e": e, "label": l} for s, e, l in R.find(text) if l in self.hybrid]
                    spans = _combine(spans, rule, self.hybrid)
                out[orig_j] = spans
        return out


# ------------------------------------------------------------------ linking (model2/build_pairs.py)
RESPECTIVELY = re.compile(r"(?i)\brespectively\b")
CITE_OPEN = re.compile(r"\[[\d,;\s–-]*$")             # "ZoeDepth [10]": a citation number, not a value
CITE_CLOSE = re.compile(r"^[\d,;\s–-]*\]")
SCI_TAIL = re.compile(r"^\s?[−-]\s?\d{1,2}(?![\d.])")  # PDF text "10 −6" for 10^-6: the tagger stops at "10"
DEC_TAIL = re.compile(r"^\s*\.\s*\d+(?:[eE][+-]?\d+)?")  # PDF text "0 . 9" or truncated "0" before ".9"
TOKEN_TAIL = re.compile(r"^(?:[^\s,;:\)\]}]|,\d{3}(?!\d))+")  # extend truncated numeric value until whitespace/list sep
PCT_TAIL = re.compile(r"^\s*%")                          # PDF text "45 %" where "%" was split off
LIST_SEP = re.compile(r"^\s*(?:,\s*and|,|and)\s*(?:the\s+)?$")
VAL_LIST_SEP = re.compile(r"^\s*(?:,\s*and|,|and|or|to|/|–|-|vs\.?)\s*(?:the\s+)?$", re.I)
PREV_VAL_IN_LIST = re.compile(
    r"(?<![A-Za-z0-9_.\-/])([-−+]?\d+(?:,\d{3})*(?:\s*\.\s*\d+)?\s*%?)\s*(?:,\s*and|,|and|or|to|/|–|-)\s*$", re.I
)
LR_NOT_BASE = re.compile(r"(?i)^\s*(multipliers?|decay|schedul\w*|warm-?up|scal(e|ing))\b")  # "learning rate multiplier of 0"
# "+13.5 mIoU", "a drop of 3.7 in mIoU", "a 5% promotion of accuracy": the metric follows
METRIC_AFTER = re.compile(r"^\s*(?:in\s+|(?:[A-Za-z]+\s+){1,2}(?:of|in)\s+(?:the\s+)?)?$")
CLAUSE_BREAK = re.compile(r"(?i);|\b(?:while|whereas|although|though|however)\b")
NON_METRIC_VAL_AFTER = re.compile(
    r"(?i)^\s*(?:of\s+(?:the\s+)?(?:data|dataset|training|test|val\w*|samples?|images?|tokens?|parameters?|weights?|pixels?|frames?)"
    r"|faster|speedup|smaller|larger|less|fewer|more)\b"
)
DATASET_SPLIT_TAIL = re.compile(r"(?i)\s+(?:val|validation|test|dev|train|training|benchmark|dataset|split)$")


# a hyperparameter value with its sign: "batch size of -1", "momentum −0.5", "steps= -3". Not "10 − 4" (an exponent
# or a range: a number before the sign) and not "ResNet-50" (a letter right before the sign)
SIGN_BEFORE = re.compile(r"(?:^|[\s=(:])([-−])\s?$")
NUM_BEFORE_SIGN = re.compile(r"\d\s*$")
SIGN_ONLY_TAIL = re.compile(r"^\s?\d+(?:,\d{3})*(?:\.\d+)?")
# "-1 epochs", "99999 training epochs", "-2 K iterations", "0 steps": a count written before its name
COUNT_BEFORE = re.compile(r"(?<![\w.,\-−])([-−]?\d+(?:,\d{3})*(?:\.\d+)?(?:\s?[kKM](?![\w]))?)\s*"
                          r"((?:training\s+|warm-?up\s+)?(?:epochs?|iterations?|iters|steps?))\b(?!\s*sizes?\b)", re.I)
# the value after a tagged hyperparameter name: "momentum -0.5", "learning rate of 0.001", "batch size is set to 32"
VALUE_AFTER_NAME = re.compile(r"^(?:\s+\w+){0,2}?\s*(?:of|is|was|=|to|as|:)?\s*(?:set\s+to\s+|fixed\s+to\s+)?"
                              r"((?<![\d.])[-−]?\s?" + R.NUM + r")")


# a negative cost the tagger missed: "-5 FPS", "about -3 seconds to upscale a frame", "-2M parameters"
NEG_COST = re.compile(r"(?<![\w.\-−])([-−]\s?\d+(?:,\d{3})*(?:\.\d+)?(?:\s?[KMGB](?![a-z]))?)\s*"
                      r"(FPS|fps|frames per second|parameters|params|seconds?|secs?|ms|milliseconds|hours?|G?FLOPs)\b")


def _backfill_cost(text: str, spans: list[dict]) -> list[dict]:
    spans = list(spans)
    for m in NEG_COST.finditer(text):
        (vs, ve), (us, ue) = m.span(1), m.span(2)
        if any(x["s"] < ue and us < x["e"] and x["label"] != "METRIC" for x in spans):
            continue
        val = next((x for x in spans if x["label"] == "VALUE" and x["s"] < ve and vs < x["e"]), None)
        if val is not None:
            val["s"] = min(val["s"], vs)                 # the tagger kept "5" of "-5 FPS"
        elif any(x["s"] < ve and vs < x["e"] for x in spans):
            continue
        else:
            spans.append({"s": vs, "e": ve, "label": "VALUE"})
        if not any(x["label"] == "METRIC" and x["s"] < ue and us < x["e"] for x in spans):
            spans.append({"s": us, "e": ue, "label": "METRIC"})
    return spans


def _signed_hvalue(text: str, x: dict) -> None:
    """Pull a minus sign the tagger left out into the value, or the number into a value tagged as the sign alone."""
    raw = text[x["s"]:x["e"]].strip()
    if raw in ("-", "−"):
        m = SIGN_ONLY_TAIL.match(text[x["e"]:])
        if m:
            x["e"] += m.end()
        return
    if not raw[:1].isdigit():
        return
    w = text[max(0, x["s"] - 3):x["s"]]
    m = SIGN_BEFORE.search(w)
    if m and not NUM_BEFORE_SIGN.search(text[:x["s"] - (len(w) - m.start(1))]):
        x["s"] -= len(w) - m.start(1)


def _backfill_hparams(text: str, spans: list[dict]) -> list[dict]:
    """Hyperparameter settings the tagger missed: a count before its name ("-1 epochs", "99999 epochs"), and the
    value after a tagged name that has none ("momentum -0.5")."""
    spans = list(spans)
    taken = lambda s, e: any(x["s"] < e and s < x["e"] for x in spans)
    for m in COUNT_BEFORE.finditer(text):
        (vs, ve), (ns, ne) = m.span(1), m.span(2)
        if taken(ns, ne) and not any(x["label"] == "HPARAM_NAME" and x["s"] < ne and ns < x["e"] for x in spans):
            continue                                     # the word is tagged as something else
        if CITE_OPEN.search(text[:vs]) and CITE_CLOSE.match(text[ve:]):
            continue
        if not taken(ns, ne):
            spans.append({"s": ns, "e": ne, "label": "HPARAM_NAME"})
        if not taken(vs, ve):
            spans.append({"s": vs, "e": ve, "label": "HPARAM_VALUE"})
    for n in [x for x in spans if x["label"] == "HPARAM_NAME"]:
        if K.hparam_family(text[n["s"]:n["e"]])[0] in (None, "epochs", "steps"):
            continue                                     # a count is written before its name: "for 300 epochs using 1%"
        m = VALUE_AFTER_NAME.match(text[n["e"]:n["e"] + 40])
        if not m:
            continue
        vs, ve = n["e"] + m.start(1), n["e"] + m.start(1) + len(m.group(1).rstrip())
        if not taken(n["e"], ve):                        # nothing tagged between the name and the number
            spans.append({"s": vs, "e": ve, "label": "HPARAM_VALUE"})
    return spans


def clean_spans(text: str, spans: list[dict]) -> list[dict]:
    """Fix the tagger's spans before linking: citation numbers are no values, "10 −6" is one value (10^-6),
    truncated decimals ("0" before ".9" or "0 . 9") and split "%" are joined, missed numbers in a value list
    ("45% and 50% mAP") are backfilled, and letterless METRIC spans are dropped. A hyperparameter value keeps its
    minus sign, and settings the tagger missed ("-1 epochs", "momentum -0.5") are added."""
    out = []
    for x in sorted(_backfill_cost(text, _backfill_hparams(text, [dict(s) for s in spans])), key=lambda s: (s["s"], s["e"])):
        x = dict(x)
        if x["label"] == "HPARAM_VALUE":
            _signed_hvalue(text, x)
        if x["label"] in ("VALUE", "HPARAM_VALUE"):
            if CITE_OPEN.search(text[:x["s"]]) and CITE_CLOSE.match(text[x["e"]:]):
                continue
            raw = text[x["s"]:x["e"]]
            if re.search(r"\d", raw):
                mt = TOKEN_TAIL.match(text[x["e"]:])
                if mt:
                    x["e"] += mt.end()
                    raw = text[x["s"]:x["e"]]
            while x["e"] > x["s"] and text[x["e"] - 1] in ",.;:)]}":
                x["e"] -= 1
            raw = text[x["s"]:x["e"]]
            if "." not in raw and re.search(r"\d$", raw):
                md = DEC_TAIL.match(text[x["e"]:])
                if md:
                    x["e"] += md.end()
                    raw = text[x["s"]:x["e"]]
            if re.search(r"(^|[×x·]\s?)10$", raw):
                m = SCI_TAIL.match(text[x["e"]:])
                if m:
                    x["e"] += m.end()
                    raw = text[x["s"]:x["e"]]
            if not raw.endswith("%"):
                mp = PCT_TAIL.match(text[x["e"]:])
                if mp:
                    x["e"] += mp.end()
        if x["label"] == "METRIC" and not re.search(r"[A-Za-z]", text[x["s"]:x["e"]]):
            continue
        if out and out[-1]["label"] == x["label"] and x["s"] < out[-1]["e"]:
            out[-1]["e"] = max(out[-1]["e"], x["e"])
            continue
        out.append(x)

    # Backfill untagged numbers immediately preceding a VALUE in a list (e.g. "45% and 50% mAP" where "45%" was O)
    extra = []
    occupied = [(x["s"], x["e"]) for x in out]
    for x in out:
        if x["label"] != "VALUE":
            continue
        anchor_pct = text[x["s"]:x["e"]].strip().endswith("%")
        cur_s = x["s"]
        while True:
            m = PREV_VAL_IN_LIST.search(text[:cur_s])
            if not m:
                break
            ns, ne = m.start(1), m.end(1)
            ntxt = m.group(1).strip()
            if anchor_pct and not ntxt.endswith("%"):
                break                                    # avoid grabbing non-% counts before "50%"
            if CITE_OPEN.search(text[:ns]) and CITE_CLOSE.match(text[ne:]):
                break
            if any(ns < oe and os_ < ne for os_, oe in occupied):
                break
            extra.append({"s": ns, "e": ne, "label": "VALUE"})
            occupied.append((ns, ne))
            cur_s = ns
    if extra:
        out = sorted(out + extra, key=lambda s: (s["s"], s["e"]))
    return out


def _runs(items: list[dict], text: str, sep=LIST_SEP) -> list[list[dict]]:
    """Group spans into lists written "A, B and C"."""
    runs = []
    for x in items:
        if runs and sep.match(text[runs[-1][-1]["e"]:x["s"]]):
            runs[-1].append(x)
        else:
            runs.append([x])
    return runs


def links(text: str, spans: list[dict]) -> list[tuple[str, dict, dict]]:
    """PA1 pair linking inside one sentence. METRIC-VALUE and HPARAM follow position and list order;
    DATASET-METRIC pairs every dataset with every metric; OPTIMIZER-HPARAM keeps only pairs a rule applies to."""
    sp = sorted(clean_spans(text, spans), key=lambda x: x["s"])
    by = defaultdict(list)
    for x in sp:
        by[x["label"]].append(x)
    out = []
    val_done = set()
    val_runs = _runs(by["VALUE"], text, VAL_LIST_SEP)
    # Parallel metric & value lists: "AP and AR are 45% and 50%, respectively" -> pair 1-to-1
    for mr in _runs(by["METRIC"], text):
        if len(mr) < 2:
            continue
        nxt = next((vr for vr in val_runs if vr[0]["s"] >= mr[-1]["e"]), None)
        if nxt and len(nxt) == len(mr) and nxt[0]["s"] - mr[-1]["e"] <= 40 and \
                not CLAUSE_BREAK.search(text[mr[-1]["e"]:nxt[0]["s"]]) and \
                not any(mr[-1]["e"] <= m["s"] < nxt[0]["s"] for m in by["METRIC"]):
            for m, v in zip(mr, nxt):
                out.append(("METRIC-VALUE", m, v))
                val_done.add(id(v))
    for vr in val_runs:                       # METRIC -> VALUE cluster: "45% and 50% mAP" pairs all values in run to mAP
        if all(id(v) in val_done for v in vr):
            continue
        right = [m for m in by["METRIC"] if m["s"] >= vr[-1]["e"] and METRIC_AFTER.match(text[vr[-1]["e"]:m["s"]])]
        left = [m for m in by["METRIC"] if m["e"] <= vr[0]["s"] and vr[0]["s"] - m["e"] <= 80
                and not CLAUSE_BREAK.search(text[m["e"]:vr[0]["s"]])]
        for v in vr:
            if id(v) in val_done:
                continue
            vtxt = text[v["s"]:v["e"]].strip()
            is_mult = vtxt.endswith(("×", "x", "X"))
            non_metric_ctx = bool(NON_METRIC_VAL_AFTER.match(text[v["e"]:]))
            if right:
                out.append(("METRIC-VALUE", right[0], v))
                val_done.add(id(v))
            elif left:
                m = left[-1]
                fam, _ = K.metric_family(text[m["s"]:m["e"]])
                if (is_mult or non_metric_ctx) and fam != "cost":
                    continue
                out.append(("METRIC-VALUE", m, v))
    names = by["HPARAM_NAME"]
    done = set()
    # "the epoch number and learning rate are set to 1,000 and 1e-5": two lists of the same length, paired in order
    after_of = {id(v): [n for n in names if n["s"] >= v["e"] and n["s"] - v["e"] <= 2 and not text[v["e"]:n["s"]].strip()]
                for v in by["HPARAM_VALUE"]}
    vruns = _runs([v for v in by["HPARAM_VALUE"] if not after_of[id(v)]], text)
    for nr in _runs(names, text):
        if len(nr) < 2:
            continue
        nxt = next((r for r in vruns if r[0]["s"] >= nr[-1]["e"]), None)
        if nxt and len(nxt) == len(nr) and nxt[0]["s"] - nr[-1]["e"] <= 40 and \
                not any(nr[-1]["e"] <= m["s"] < nxt[0]["s"] for m in names):
            for n, v in zip(nr, nxt):
                out.append(("HPARAM", n, v))
                done.add(id(v))
    in_list = {id(v) for r in vruns if len(r) >= 2 for v in r}
    for v in by["HPARAM_VALUE"]:             # first value after the name, or "300 epochs"
        if id(v) in done or id(v) in in_list:
            continue                         # "learning rate are set to 1,000 and 1e-5": which value is whose is unclear
        before = [n for n in names if n["e"] <= v["s"] and v["s"] - n["e"] <= 40]
        # "300 epochs" but not "momentum 0.9, batch size 128": only a space between the value and the name
        after = after_of[id(v)]
        if after:
            out.append(("HPARAM", after[0], v))
        elif before:
            n = before[-1]
            if not any(n["e"] <= m["s"] < v["s"] for m in names if m is not n) and \
                    not (K.hparam_family(text[n["s"]:n["e"]])[0] == "lr" and LR_NOT_BASE.match(text[n["e"]:])):
                out.append(("HPARAM", n, v))
    for o in by["OPTIMIZER"]:
        for n in names:
            if K.judge_optimizer(text[o["s"]:o["e"]], text[n["s"]:n["e"]]) is not None:
                out.append(("OPTIMIZER-HPARAM", o, n))
    for d in by["DATASET"]:
        for m in by["METRIC"]:
            out.append(("DATASET-METRIC", d, m))
    resp = bool(RESPECTIVELY.search(text))
    # "A and B are set to x and y, respectively": nearest-left linking is wrong, keep only adjacent pairs
    return [(t, a, b) for t, a, b in out
            if id(b) in done or id(b) in val_done
            or not (resp and t in ("HPARAM", "METRIC-VALUE") and a["e"] <= b["s"] and b["s"] - a["e"] > 8)]


def mark(text: str, a: tuple, b: tuple) -> str:
    (s1, e1, t1), (s2, e2, t2) = sorted([(a[0], a[1], "a"), (b[0], b[1], "b")])
    return (text[:s1] + f"<{t1}> " + text[s1:e1] + f" </{t1}>" + text[e1:s2] + f"<{t2}> " + text[s2:e2] + f" </{t2}>"
            + text[e2:])


# ------------------------------------------------------------------ Model 3
class CompatChecker:
    """Rules (knowledge.py) for HPARAM / OPTIMIZER-HPARAM; the SciBERT pair classifier for METRIC-VALUE;
    DATASET-METRIC from the dataset's task: dev knowledge (seen_datasets.json) plus the metrics the same paper
    reports with that dataset in other sentences (unseen dataset without such evidence -> UNKNOWN)."""

    def __init__(self, model_dir: str | Path, device: str | None = None, min_support: int = 1):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        self.torch = torch
        d = Path(model_dir)
        cfg = json.loads((d / "fieldcompat_config.json").read_text(encoding="utf-8"))
        self.labels, self.max_len = cfg["labels"], int(cfg["max_len"])
        self.tok = AutoTokenizer.from_pretrained(d)
        self.model = AutoModelForSequenceClassification.from_pretrained(d).eval()
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model.to(self.device)
        s = d / "seen_datasets.json"
        self.seen = {k: set(v) for k, v in json.loads(s.read_text(encoding="utf-8")).items()} if s.exists() else {}
        self.min_support = min_support

    @staticmethod
    def _window(text: str, n: int = 600) -> str:
        i, j = text.find("<"), text.rfind(">")
        s = max(0, min(i - 200, len(text) - n))
        return text[s:max(j + 200, s + n)]

    def _classify(self, pairs: list[dict], bs: int = 32) -> list[str]:
        if not pairs:
            return []
        use_bf16 = self.device == "cpu" and bool(
            getattr(self.torch.cpu, "_is_avx512_bf16_supported", lambda: False)()
        )
        res = []
        for i in range(0, len(pairs), bs):
            chunk = pairs[i:i + bs]
            enc = self.tok([p["type"] + " : " + p["a"] + " | " + p["b"] for p in chunk],
                           [self._window(p["marked"]) for p in chunk], truncation="only_second",
                           max_length=self.max_len, padding=True, return_tensors="pt")
            with self.torch.inference_mode(), self.torch.amp.autocast("cpu", dtype=self.torch.bfloat16, enabled=use_bf16):
                logits = self.model(**{k: v.to(self.device) for k, v in enc.items()}).logits.float()
            res += [self.labels[q] for q in logits.argmax(-1).cpu().tolist()]
        return res

    def __call__(self, pairs: list[dict]) -> list[dict]:
        ctx = defaultdict(list)                       # dataset -> [(sentence, coarse metric group)] in this paper
        for p in pairs:
            if p["type"] == "DATASET-METRIC":
                fam, _ = K.metric_family(p["b"])
                if fam and fam != "cost":
                    ds_norm = DATASET_SPLIT_TAIL.sub("", p["a"].strip()).strip().lower()
                    ctx[ds_norm].append((p["sid"], K.TASK.get(fam, fam)))
        need = []
        for i, p in enumerate(pairs):
            lab, by = None, "rule"
            if p["type"] == "HPARAM":
                lab = K.judge_hparam(p["a"], p["b"]) or "UNKNOWN"
            elif p["type"] == "OPTIMIZER-HPARAM":
                lab = K.judge_optimizer(p["a"], p["b"]) or "UNKNOWN"
            elif p["type"] == "DATASET-METRIC":
                fam, _ = K.metric_family(p["b"])
                if fam == "cost":
                    lab = "COMPATIBLE"
                elif not fam:
                    lab = "UNKNOWN"
                else:
                    ds_key = p["a"].strip()
                    ds_norm = DATASET_SPLIT_TAIL.sub("", ds_key).strip()
                    other = [(k, g) for k, g in ctx.get(ds_norm.lower(), []) if k != p["sid"]]
                    seen_g = self.seen.get(ds_key) or self.seen.get(ds_norm) or set()
                    groups = {g for _, g in other} | seen_g
                    support = len({k for k, _ in other}) + (self.min_support if seen_g else 0)
                    if support < self.min_support or not groups:
                        lab, by = "UNKNOWN", "paper"
                    else:
                        lab = "COMPATIBLE" if K.TASK.get(fam, fam) in groups else "UNUSUAL"
                        by = "paper" if other else "rule"
                        p["groups"] = sorted(groups)          # for the explanation of a finding
            else:
                need.append(i)
                continue
            p["label"], p["by"] = lab, by
        for i, lab in zip(need, self._classify([pairs[i] for i in need]) if need else []):
            p = pairs[i]
            if p["type"] == "METRIC-VALUE" and lab in FLAG and "text" in p:
                # the classifier reads the sentence, not the metric's range: a flag stands only when the value is
                # really outside what the metric allows ("variance 11.03", "recall of 0", "+3.7 mAP" are fine)
                rule = K.judge_metric_value(p["a"], p["b"], p["text"], p["b_span"][0])
                if rule not in FLAG:
                    lab = "COMPATIBLE" if rule == "COMPATIBLE" else "UNKNOWN"
            elif p["type"] == "METRIC-VALUE" and "text" in p and \
                    K.metric_value_impossible(p["a"], p["b"], p["text"], p["b_span"][0]):
                # and the other way round: "mIoU 141", "NaN % accuracy", "-5 FPS" are wrong whatever the model reads
                p["label"], p["by"] = "INCOMPATIBLE", "rule"
                continue
            p["label"], p["by"] = lab, "model"
        return pairs


# ------------------------------------------------------------------ engine
_ENGINE: dict = {}
_LOCK = threading.Lock()


def get_engine():
    """(FieldTagger, CompatChecker) when both models are installed, else None (loaded once per process)."""
    with _LOCK:                                       # the job worker and an API request may ask at the same time
        if "e" not in _ENGINE:
            t = _dir("PAPERGUARD_FIELD_TAGGER_DIR", "field_tagger", "fieldtagger_config.json")
            c = _dir("PAPERGUARD_FIELD_COMPAT_DIR", "field_compat", "fieldcompat_config.json")
            try:
                _ENGINE["e"] = (FieldTagger(t), CompatChecker(c)) if t and c else None
                _ENGINE["why"] = None if t and c else "models not installed (backend/models/field_tagger, field_compat)"
            except Exception as e:                    # no torch / broken model: the rest of the module still runs
                _ENGINE["e"], _ENGINE["why"] = None, f"{type(e).__name__}: {e}"
    return _ENGINE["e"]


def engine_status() -> str:
    """For /api/health, without loading anything: "not loaded", "ready" or why the models are unavailable."""
    if "e" not in _ENGINE:
        return "not loaded"
    return "ready" if _ENGINE["e"] else _ENGINE["why"]


def check_fields(sents: list, engine=None) -> dict:
    """Run Model 2 + Model 3 on the paper's sentences (consistency.document.Sentence). Never raises."""
    t0 = time.perf_counter()
    eng = engine or get_engine()
    if eng is None:
        return {"schema": SCHEMA, "available": False, "reason": _ENGINE.get("why"), "card": None, "pairs": [], "findings": []}
    tagger, checker = eng
    use = [s for s in sents if s.section_kind not in SKIP_SECTIONS and len(s.text.strip()) >= 15]
    spans = tagger([s.text for s in use])
    card = defaultdict(Counter)
    where = defaultdict(lambda: defaultdict(list))   # label -> name -> [[page, bbox], ...] (one per mention)
    pairs = []
    for sid, (s, sp) in enumerate(zip(use, spans)):
        sp = clean_spans(s.text, sp)
        for x in sp:
            name = s.text[x["s"]:x["e"]]
            card[x["label"]][name] += 1
            boxes = s.boxes(x["s"], x["e"])
            if boxes and len(where[x["label"]][name]) < 20:
                where[x["label"]][name].append([boxes[0][0], boxes[0][1]])
        for typ, a, b in links(s.text, sp):
            pairs.append({"sid": sid, "type": typ, "text": s.text, "a": s.text[a["s"]:a["e"]], "b": s.text[b["s"]:b["e"]],
                          "a_span": (a["s"], a["e"]), "b_span": (b["s"], b["e"]),
                          "marked": mark(s.text, (a["s"], a["e"]), (b["s"], b["e"]))})
    checker(pairs)
    all_pairs = []
    findings = []
    for p in pairs:
        s = use[p["sid"]]
        lo, hi = min(p["a_span"][0], p["b_span"][0]), max(p["a_span"][1], p["b_span"][1])
        boxes = [[pg, bb] for pg, bb in s.boxes(lo, hi)]
        item = {"id": f"P-{len(all_pairs) + 1:03d}", "type": p["type"], "label": p["label"], "by": p["by"],
                "a": p["a"], "b": p["b"], **({"groups": p["groups"]} if "groups" in p else {}),
                "sentence": s.text, "page": s.page, "section": s.section_title or s.section_kind, "boxes": boxes}
        if p["label"] in FLAG:
            item.update(explain({**p, "sentence": s.text}))
            findings.append({**item, "id": f"F2-{len(findings) + 1:03d}"})
        all_pairs.append(item)
    return {"schema": SCHEMA, "available": True,
            "card": {L: [n for n, _ in card[L].most_common(30)] if card[L] else "NOT_MENTIONED" for L in FIELDS},
            "locations": {L: {n: where[L][n] for n, _ in card[L].most_common(30) if where[L][n]} for L in FIELDS},
            "n_sentences": len(use), "n_pairs": len(pairs), "labels": dict(Counter(p["label"] for p in pairs)),
            "by_type": {t: dict(Counter(p["label"] for p in pairs if p["type"] == t))
                        for t in ("METRIC-VALUE", "HPARAM", "OPTIMIZER-HPARAM", "DATASET-METRIC")},
            "pairs": all_pairs, "findings": findings, "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1)}
