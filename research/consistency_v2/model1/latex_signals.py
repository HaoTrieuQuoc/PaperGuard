"""Paper-level name evidence from the LaTeX source, for the Model 1 silver labeller.

  paper_names(doc, latex_id, sents, own) -> {surface name: (LABEL, source)}

Every source reads only the paper itself (no cross-paper dictionary), so it is safe for any split:
  macro    \\newcommand{\\method}{MPVR}, \\newcommand{\\OursData}{Feint6K}: the macro NAME says what it holds
  title    "SEA-RAFT: Simple, Efficient ..." -> SEA-RAFT is the paper's own MODEL ("... Benchmark" -> DATASET)
  table    exact names the paper's LaTeX tables put in model rows / dataset groups / metric columns
  context  "X dataset", "X [CITE] benchmark", "X baseline", "X backbone", "in terms of X" in the paper's own text;
           a name is kept when its votes agree (>= 2 votes, or 1 vote and no vote for another label)
Generic metric names (PSNR, mIoU, top-1 accuracy, ...) are a short hand-written list of standard evaluation
measures, not taken from any labelled data.
"""
from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE.parents[1]
sys.path.insert(0, str(RES / "latex_fusion"))
import pglatex as P  # noqa: E402
import unified as U  # noqa: E402

CITE = r"(?:\s*\[(?:CITE|[\d,\s–-]+)\])?"
NAME = r"([A-Z][A-Za-z0-9]*(?:[-+/.:][A-Za-z0-9]+)*(?:\s(?:[A-Z][A-Za-z0-9]*(?:[-+/.][A-Za-z0-9]+)*|v\d+(?:\.\d+)?|\d+[A-Za-z]?))?(?:\s(?:[A-Z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*|v\d+(?:\.\d+)?))?)"
STOP = set("""The A An We Our This These That Those It Its In On At As For Of And Or But If When While Since Table Tab
Fig Figure Figs Section Sec Eq Eqs Equation Appendix Supp Supplementary However Moreover Furthermore Thus Therefore Note
Here Then First Second Third Finally Also Both Each All Some Most Such Other Unlike Compared Following Besides
Specifically Similarly Additionally Overall Instead Using Based Given Existing Previous Prior Recent Several Many
Ours Baseline Baselines Method Methods Model Models Dataset Datasets Benchmark Benchmarks Real Synthetic Large Small
Base Full Main Our Experiment Experiments Results Training Testing Evaluation Implementation Details Ablation Stage
Step Image Images Video Videos Text Point Points English Chinese Gaussian Transformer Transformers CNN GPU GPUs NVIDIA
Tesla PyTorch TensorFlow Python Adam AdamW SGD SoTA SOTA SotA DNN DNNs RGB RGB-D GAN GANs CNNs LLM LLMs VLM VLMs
MLLM MLLMs MLP MLPs NAS AI API URL CPU RNN LSTM""".split())
ADJ = re.compile(r"-(?:based|like|powered|style|aware|guided|free|driven|specific|level|wise|only|centric|conditioned)$")
DATA_AFTER = re.compile(r"^" + CITE + r"\s+(?:dataset|datasets|benchmark|benchmarks|corpus|corpora|test\s+set|"
                        r"training\s+set|validation\s+set|val\s+set|train\s+set|split)\b")
MODEL_AFTER = re.compile(r"^" + CITE + r"\s+(?:baseline|baselines|backbone|backbones|model|models|method|methods|"
                         r"encoder|decoder|detector|network|architecture|framework|approach|tracker|segmenter)\b")
DATA_BEFORE = re.compile(r"\b(?:trained|train|pre-?trained|evaluated|evaluate|tested|test|experiments|results|"
                         r"benchmarked|fine-?tuned)\s+on\s+(?:the\s+)?$")
MODEL_BEFORE = re.compile(r"\b(?:compared?\s+(?:with|to|against)|outperforms?|outperforming|surpass(?:es|ing)?|"
                          r"than|over|baselines?\s+(?:such\s+as|like|including)|methods?\s+(?:such\s+as|like|including))"
                          r"\s+(?:the\s+)?$")
METRIC_BEFORE = re.compile(r"\b(?:in\s+terms\s+of|measured\s+(?:by|with|via|using)|metrics?\s+(?:such\s+as|like|"
                           r"including)|evaluated\s+(?:by|with|using))\s+(?:the\s+)?$")
METRIC_AFTER = re.compile(r"^" + CITE + r"\s+(?:score|scores|metric|metrics)\b")

# standard evaluation measures, case-sensitive
METRIC_TOKENS = """mAP AP AP50 AP75 APs APm APl mIoU IoU mAcc PSNR SSIM LPIPS MS-SSIM FID KID FVD CLIPScore CLIP-T
CLIP-I BLEU BLEU-4 METEOR ROUGE ROUGE-L CIDEr SPICE F1 mF1 AUC AUROC AUPR EER RMSE MAE MSE AbsRel SqRel EPE NDS
mAPH PQ HOTA MOTA IDF1 SPL NDCG mAP50 MPJPE PA-MPJPE FPS WER CER Dice HD95 MRR Top-1 Top-5 BPP""".split()
METRIC_PHRASES = ["top-1 accuracy", "top-5 accuracy", "Top-1 accuracy", "Top-5 accuracy", "accuracy", "Accuracy",
                  "success rate", "Success Rate", "Chamfer distance", "Chamfer Distance", "F1 score", "F1-score",
                  "average precision", "mean average precision", "mean IoU", "perplexity", "recall", "precision"]
METRIC_WORDS = METRIC_TOKENS + METRIC_PHRASES
METRIC_RE = re.compile(r"(?<![\w@-])(" + "|".join(re.escape(m) for m in sorted(set(METRIC_WORDS), key=len, reverse=True))
                       + r")(?![\w@-])")
AT_K = re.compile(r"(?<![\w-])((?:R|Recall|P|Precision|Hit|HR|NDCG|mAP|AP|Acc|SR)@\d+(?:\.\d+)?)(?![\w])")
GENERIC_LOWER = {"recall", "precision", "accuracy", "perplexity"}   # metric only near a value or metric context

MACRO_MODEL = re.compile(r"(?i)(method|ours|our|model|name|project|approach|algo|net|frame|system|short|abbr)")
MACRO_DATA = re.compile(r"(?i)(data|bench|corpus)")


@lru_cache(maxsize=None)
def _pairs():
    import json
    return {json.loads(l)["pdf_id"]: json.loads(l)["latex_id"] for l in open(U.OUT / "pairs.jsonl", encoding="utf-8")}


def macro_names(pid: str) -> dict[str, str]:
    root = U.D / "Latex" / _pairs()[pid]
    try:
        main = P.pick_main(root)
        s = P.flatten(root, main).text
        mac = P.collect_macros(s)
    except Exception:                                       # noqa: BLE001
        return {}
    out = {}
    for k, (n, _d, body) in mac.items():
        if n:
            continue
        if re.search(r"\\(?:raisebox|includegraphics|color|textcolor|scalebox|resizebox|tikz|url|href|footnote)", body):
            continue
        body = re.sub(r"\\(?:hspace|kern|mkern|hskip)\*?\s*\{?-?[\d.]+\s*(?:em|ex|pt|mu)\}?|\\xspace|\\!|\\,", "", body)
        try:
            t = P.clean(body, mac).strip()
        except Exception:                                   # noqa: BLE001
            continue
        t = t.strip(" .~")
        if not (2 <= len(t) <= 30) or not re.search(r"[A-Z]", t) or re.search(r"[\\$^_{}]", t) or len(t.split()) > 3:
            continue
        if t in STOP or re.fullmatch(r"(?:[A-Z]\.?)+[a-z]?\.?|R\d|Rn|E\.g\.+|I\.e\.+|C\.?f\.+|Fig.*|Eq.*|Appx|URL", t):
            continue
        if any(w[0].islower() and not re.search(r"[A-Z0-9]", w) for w in t.split()) or re.search(r"[\[\]():]|\.(?!\d)", t):
            continue
        if MACRO_DATA.search(k) or re.search(r"Bench\d*$|-?\d+[kKM]$", t):
            out[t] = "DATASET"
        elif MACRO_MODEL.search(k):
            out[t] = "MODEL"
    return out


def title_name(title: str) -> dict[str, str]:
    m = re.match(r"\s*([A-Z][\w\-+.²³]*(?:\s[A-Z0-9][\w\-+.]*)?)\s*:\s*(.*)", title or "")
    if not m or m.group(1) in STOP or len(m.group(1)) < 3:
        return {}
    rest = m.group(2).lower()
    lab = "DATASET" if re.search(r"\b(benchmark|dataset|corpus)\b", rest) and not re.search(r"\bmethod|model\b", rest) \
        else "MODEL"
    return {m.group(1): lab}


def context_votes(texts: list[str]) -> dict[str, Counter]:
    votes: dict[str, Counter] = defaultdict(Counter)
    for text in texts:
        for m in re.finditer(r"(?<![\w-])" + NAME + r"(?![\w-])", text):
            name = m.group(1).rstrip(".:")
            first = name.split()[0]
            if first in STOP or name in STOP or len(name) < 2 or name.isdigit() or ADJ.search(name):
                continue
            after, before = text[m.end():m.end() + 40], text[max(0, m.start() - 40):m.start()]
            if DATA_AFTER.match(after) or DATA_BEFORE.search(before):
                votes[name]["DATASET"] += 1
            if MODEL_AFTER.match(after) or MODEL_BEFORE.search(before):
                votes[name]["MODEL"] += 1
            if METRIC_AFTER.match(after) or METRIC_BEFORE.search(before):
                votes[name]["METRIC"] += 1
    return votes


def paper_names(pid: str, title: str, texts: list[str], own_raw: dict[str, str]) -> dict[str, tuple[str, str]]:
    """surface name -> (label, source). own_raw: exact table names -> label (from the paper's LaTeX tables)."""
    out: dict[str, tuple[str, str]] = {}
    for nm, lab in own_raw.items():
        if len(nm) >= 2 and nm not in STOP:
            out.setdefault(nm, (lab, "table"))
    for nm, (lab) in context_votes(texts).items():
        c = lab.most_common()
        top, n = c[0]
        if nm in out:                                     # a table row typed MODEL that the text calls a dataset
            if out[nm][0] == "MODEL" and lab["DATASET"] >= 1 and not lab["MODEL"]:
                out[nm] = ("DATASET", "context")
            continue
        need = 3 if re.fullmatch(r"[A-Z]{2,4}s?", nm) else 2
        if n >= need and (len(c) == 1 or c[1][1] * 2 < n):
            out[nm] = (top, "context")
    for nm, lab in title_name(title).items():          # own name: overrides the table / context guess
        out[nm] = (lab, "title")
    tit = title_name(title)
    body = "\n".join(texts)
    for nm, lab in macro_names(pid).items():        # a macro must also be written in the paper's text
        if len(re.findall(r"(?<![\w-])" + re.escape(nm) + r"(?![\w-])", body)) >= 2:
            out[nm] = (tit.get(nm, lab), "macro")
    return out


def find_names(text: str, names: dict[str, tuple[str, str]]):
    """every whole-word, case-sensitive occurrence of a paper name, longest names first."""
    for nm in sorted(names, key=len, reverse=True):
        for m in re.finditer(r"(?<![\w-])" + re.escape(nm) + r"(?![\w-]|\.\d)", text):
            yield m.start(), m.end(), names[nm][0], names[nm][1]


VALUE_CUE = re.compile(r"(?:\b(?:by|of|to|from|achieves?|achieving|reaches|reaching|obtains?|attains?|yields?|"
                       r"improves?|gains?|drops?|boosts?)\s+(?:about\s+|around\s+|up\s+to\s+|nearly\s+|only\s+)?|[+↑↓])$")


def metric_spans(text: str, has_value: bool):
    for rx in (AT_K, METRIC_RE):
        for m in rx.finditer(text):
            w = m.group(1)
            if w in GENERIC_LOWER and not has_value:
                continue
            yield m.start(1), m.end(1)
