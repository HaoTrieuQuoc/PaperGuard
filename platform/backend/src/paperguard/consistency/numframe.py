"""NumFrame: which method, dataset, metric and condition a number of the text is about (research/latex_fusion P1-P3).

A token tagger (SciBERT, fine-tuned on Kaggle) reads the previous sentence and the sentence with the target number
marked, and tags the spans that belong to THAT number:

    "<prev> [SEP] It outperforms Faster R-CNN ( <num> 43.9 </num> AP vs 58.2 AP ) ..."
          -> MODEL "Faster R-CNN", METRIC "AP"

Labels: BIO over MODEL, DATASET, METRIC, COND. Training data: the 139 dev PDF+LaTeX pairs, the fields of the LaTeX
table cell a number is linked to (by value + named fields) projected onto its sentence; no LLM, no hand labels.
The frame then decides, per field, whether a cell is the one the number is about (value_first.Cells.slots). The
model lives in backend/models/numframe (git-ignored) or $PAPERGUARD_NUMFRAME_DIR; without it nothing changes.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

MARK_L, MARK_R, SEP = "<num>", "</num>", " [SEP] "
TYPES = ("MODEL", "DATASET", "METRIC", "COND")
LABELS = ["O"] + [f"{p}-{t}" for t in TYPES for p in ("B", "I")]
MAX_PREV = 300
OURS_PHRASE = re.compile(r"\b(?:ours|our\s+(?:\w+[\s-]){0,2}?(?:method|model|approach|framework|network|system|"
                         r"pipeline|variant|baseline)s?|the\s+proposed\s+(?:\w+\s){0,2}?(?:method|model|approach|"
                         r"framework|network))\b", re.I)


# ------------------------------------------------------------------ input text (= the training format)
def frame_input(prev: str, sent: str, s: int, e: int) -> tuple[str, int, int]:
    """(text, offset of prev in text or -1, offset of the sentence start in text).
    The number sent[s:e] is wrapped as '<num> 45.3 </num>'."""
    p = (prev or "")[-MAX_PREV:]
    head = (p + SEP) if p else ""
    text = head + sent[:s] + MARK_L + " " + sent[s:e] + " " + MARK_R + sent[e:]
    return text, (0 if p else -1), len(head)


def map_sent(i: int, s: int, e: int, sent_off: int) -> int:
    """Index i of the sentence -> index in frame_input's text."""
    if i < s:
        return sent_off + i
    if i <= e:
        return sent_off + i + len(MARK_L) + 1
    return sent_off + i + len(MARK_L) + 2 + len(MARK_R)


def map_prev(i: int, prev: str) -> int | None:
    cut = len(prev or "") - len((prev or "")[-MAX_PREV:])
    return i - cut if i >= cut else None


# ------------------------------------------------------------------ string matching of a span and a cell field
_SQ = re.compile(r"[^a-z0-9]")


def clean(s: str) -> str:
    s = re.sub(r"\[(?:CITE|[\d,\s–-]+)\]", " ", s or "")
    s = re.sub(r"[↑↓⇑⇓⋆∗*†‡§¶]", " ", s)
    s = re.sub(r"\((?:%|ms|s|m)\)", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def squash(s: str) -> str:
    return _SQ.sub("", clean(s).lower())


def toks(s: str) -> set:
    return {t for t in re.findall(r"[a-z0-9]+", clean(s).lower()) if len(t) > 1 or t.isdigit()}


def same(span: str, field: str) -> bool:
    """A tagged span names a cell field: same letters (Faster R-CNN / Faster RCNN), one inside the other (>= 4
    letters), or most words shared."""
    a, b = squash(span), squash(field)
    if not a or not b:
        return False
    if a == b:
        return True
    if min(len(a), len(b)) >= 4 and (a in b or b in a):
        return True
    ta, tb = toks(span), toks(field)
    return bool(ta and tb) and len(ta & tb) / len(ta | tb) >= 0.6


def is_ours_phrase(span: str) -> bool:
    return bool(OURS_PHRASE.fullmatch(span.strip())) or span.strip().lower() in ("ours", "we", "our")


# ------------------------------------------------------------------ the model
class NumFrame:
    def __init__(self, model_dir: str | Path, device: str | None = None):
        import torch
        from transformers import AutoModelForTokenClassification, AutoTokenizer
        self.torch = torch
        self.dir = Path(model_dir)
        self.tok = AutoTokenizer.from_pretrained(self.dir)
        self.model = AutoModelForTokenClassification.from_pretrained(self.dir)
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model.to(self.device).eval()
        cfg = json.loads((self.dir / "numframe_config.json").read_text(encoding="utf-8"))
        self.labels = cfg.get("labels", LABELS)
        self.max_len = int(cfg.get("max_len", 256))

    def predict(self, prev: str, sent: str, s: int, e: int) -> dict:
        """{type: [span text, ...]} for the number sent[s:e] (spans of the previous sentence included)."""
        text, p_off, s_off = frame_input(prev, sent, s, e)
        enc = self.tok(text, truncation=True, max_length=self.max_len, return_offsets_mapping=True,
                       return_tensors="pt")
        offs = enc.pop("offset_mapping")[0].tolist()
        with self.torch.no_grad():
            pred = self.model(**{k: v.to(self.device) for k, v in enc.items()}).logits[0].argmax(-1).tolist()
        return decode(text, offs, [self.labels[i] for i in pred])


def decode(text: str, offs: list, labs: list) -> dict:
    out = {t: [] for t in TYPES}
    cur = None
    for (a, b), lab in zip(offs, labs):
        if a == b:                                   # special token
            cur = None
            continue
        if lab == "O":
            cur = None
            continue
        p, t = lab.split("-", 1)
        if p == "B" or cur is None or cur[0] != t:
            cur = [t, a, b]
            out[t].append(cur)
        else:
            cur[2] = b
    return {t: [text[a:b] for _, a, b in spans if text[a:b] not in (MARK_L, MARK_R)] for t, spans in out.items()}


_MODEL: dict = {}


def default_dir() -> Path | None:
    d = os.environ.get("PAPERGUARD_NUMFRAME_DIR")
    if d:
        return Path(d)
    p = Path(__file__).resolve().parents[3] / "models" / "numframe"
    return p if (p / "numframe_config.json").exists() else None


def get_numframe() -> NumFrame | None:
    """The NumFrame tagger when installed (env PAPERGUARD_NUMFRAME_DIR or backend/models/numframe), else None."""
    if "m" not in _MODEL:
        d = default_dir()
        try:
            _MODEL["m"] = NumFrame(d) if d and (Path(d) / "numframe_config.json").exists() else None
        except Exception:                            # no torch / broken model: the rules still run
            _MODEL["m"] = None
    return _MODEL["m"]
