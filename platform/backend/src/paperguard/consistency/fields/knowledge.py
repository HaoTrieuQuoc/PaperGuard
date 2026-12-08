# Ported from research/consistency_v2/model2/knowledge.py.
# Field knowledge for Model 3 (Field Compatibility Checker): what a metric / hyperparameter / optimizer allows.
# Used to (a) label real pairs, (b) build controlled corruptions for training, (c) the rule baseline.
# Hand-written from general ML knowledge; nothing here comes from the test papers.
import math, re

LABELS = ["COMPATIBLE", "UNUSUAL", "INCOMPATIBLE", "UNKNOWN"]

# ---------------------------------------------------------------- metrics
# family: (name regex, kind, lo, hi, typical_lo, typical_hi)
#   kind "bounded"  value must lie in [0,1] or [0,100] (percent); outside -> INCOMPATIBLE
#   kind "unit01"   value must lie in [0,1]
#   kind "nonneg"   value >= 0; outside typical -> UNUSUAL
M = r"(?i)"
METRICS = {
    "accuracy": (M + r"\b(top-?[15]\s*)?(acc\.?|accuracy|accuracies)\b|\btop-?[15]\b|\brank-?1\b", "bounded"),
    "detection": (M + r"^(COCO |overall |average |rare |box |mask )?(m?AP|AP\d*|AP@[\d.:]+|mAP@?[\d.:]+|AP_?\w{1,4}|PQ|AR|"
                  r"Panoptic Quality|OKS|Object Keypoint Similarity)$", "bounded"),
    "overlap": (M + r"^(m?IoU\w{0,4}|mIOU|V-IoU|Dice|J\s*&\s*F|J|F|PCK(@[\d.]+)?|AJ)$", "bounded"),
    "prf": (M + r"\b(recall\d*|precision|F1( score)?|F-score|AUC|AUROC|success rate|pass rate|m?R@\d+|hit rate|IDF1|"
            r"ANLS|Average Normalized Levenshtein Similarity|EM|exact match|alignment rate|Fl-all|1px(-outlier rate)?|"
            r"percentage of inliers|outlier rate)\b", "bounded"),
    "clip": (M + r"^CLIP ?Scores?$", "bounded"),
    "ssim": (M + r"^(MS-)?SSIM$", "unit01"),
    "lpips": (M + r"^LPIPS$", "unit01"),
    "psnr": (r"^PSNR$", "nonneg", 5, 70),
    "fid": (M + r"^(FID\w{0,4}|FVD|KID)$", "nonneg", 0.1, 500),
    "is": (r"^IS$", "nonneg", 1, 1000),
    "error": (M + r"^(MAE|RMSE|iRMSE|iMAE|REL|AbsRel|EPE|AEPE|endpoint-error|Fl-epe|MPJPE|PA-MPJPE|MPVPE|"
              r"Chamfer distance|CD(L\d)?|WER|CER|ATE|RPE|angular error|acceleration error|L2 error|1PE)$", "nonneg", 0, 1e4),
    "text": (M + r"^(BLEU(-\d)?|ROUGE(-\w)?|METEOR|CIDEr(-\w)?|SPICE)$", "nonneg", 0, 200),
    "cost": (M + r"^(G?FLOPs|FLOPS|G?MACs|params|#params?|(# of )?(trainable )?parameters|parameter count|latency|FPS|"
             r"throughput|(peak )?memory( footprint)?|training times?|rendering time|inference time|power (consumption|usage)|"
             r"frames per second|seconds?|secs?|ms|milliseconds|minutes|hours?)$",
             "nonneg", 0, 1e12),
}


_METRIC_STRIP = re.compile(
    r"(?i)^(?:(?:overall|average|mean|validation|val|test|training|train|final|best|top|macro|micro|weighted)\s+)+"
)
_METRIC_TAIL = re.compile(r"(?i)\s+(?:rate|score|scores|value|values|metric|metrics)$")


def metric_family(name):
    name = name.strip()
    for cand in (name, _METRIC_STRIP.sub("", name).strip(), _METRIC_TAIL.sub("", _METRIC_STRIP.sub("", name)).strip()):
        if not cand:
            continue
        for fam, spec in METRICS.items():
            if re.search(spec[0], cand):
                return fam, spec
    return None, None


NUM = re.compile(r"([-−+]?\s?\d+(?:,\d{3})*(?:\.\d+)?)\s*(%|dB|ms|s|M|G|K|k|B|x|×)?")
DELTA_CUE = re.compile(r"(?i)(\bby|\bgains?|improv\w*|boost\w*|drop\w*|reduc\w*|increas\w*|decreas\w*|lower|higher|"
                       r"outperform\w*|margin|surpass\w*|\+|−|-|up to|faster|speedup|relative)\s*(?:of\s*)?(?:about\s*|"
                       r"around\s*|nearly\s*|over\s*)?$")


def _norm_num(v):
    return re.sub(r"(?<=\d)\s*\.\s*(?=\d)", ".", v.strip())


def parse_value(v):
    m = NUM.search(_norm_num(v))
    if not m:
        return None, None
    x = float(m.group(1).replace("−", "-").replace(",", "").replace(" ", ""))
    return x, (m.group(2) or "")


# "NaN %", "Inf %", "∞": no metric or hyperparameter takes a value that is not a finite number
NONFINITE = re.compile(r"(?i)^\s*[-−+]?\s*(?:(?:nan|inf(?:inity)?)\b|∞)")


def is_nonfinite(value):
    return bool(NONFINITE.match(value))


def metric_value_impossible(metric, value, text=None, s=None):
    """A value no reading of the sentence can make right, so the rule outranks the classifier: not a finite number,
    a bounded metric (accuracy, mAP, IoU, …) above 100, or a negative cost (FPS, parameters, seconds) that is no
    change."""
    fam, spec = metric_family(metric)
    if fam is None:
        return False
    if is_nonfinite(value):
        return True
    x, unit = parse_value(value)
    if x is None or text is not None and is_delta(text, s, value):
        return False
    if spec[1] == "bounded":
        return x > 100
    return fam == "cost" and x < 0


def is_delta(text, s, value):
    return bool(DELTA_CUE.search(text[max(0, s - 30):s])) or value.strip().endswith("%p") or value.strip()[:1] in "+±"


def judge_metric_value(metric, value, text=None, s=None):
    fam, spec = metric_family(metric)
    if fam is not None and is_nonfinite(value):
        return "INCOMPATIBLE"
    x, unit = parse_value(value)
    if fam is None or x is None:
        return "UNKNOWN"
    delta = text is not None and is_delta(text, s, value)
    kind = spec[1]
    if kind == "bounded":
        hi = 100 if (unit == "%" or x > 1) else 1
        if delta:
            return "INCOMPATIBLE" if abs(x) > 100 else "COMPATIBLE"
        return "INCOMPATIBLE" if (x < 0 or x > 100) else "COMPATIBLE"
    if kind == "unit01":
        if unit == "%":
            return "INCOMPATIBLE" if not (delta or 0 <= x <= 100) else "COMPATIBLE"
        if delta:
            return "INCOMPATIBLE" if abs(x) > 1 else "COMPATIBLE"
        return "INCOMPATIBLE" if (x < 0 or x > 1) else "COMPATIBLE"
    lo, hi = spec[2], spec[3]
    if delta:
        return "COMPATIBLE"
    if x < 0:
        return "INCOMPATIBLE"
    if unit == "%" and fam in ("psnr", "fid"):
        return "COMPATIBLE"
    return "UNUSUAL" if not (lo <= x <= hi) else "COMPATIBLE"


# ---------------------------------------------------------------- hyperparameters
# kind: "lr" positive real; "count" positive integer; "unit" [0,1]; "nonneg" >= 0
H = r"(?i)"
HPARAMS = {
    "lr": (H + r"\b((initial|base|peak|max(imum)?|min(imum)?)\s+)?(learning rates?|lr)\b", "lr", 1e-7, 1.0),
    "batch": (H + r"\b(mini-?)?batch[- ]?sizes?\b", "count", 1, 65536),
    "epochs": (H + r"\b(training\s+|warm-?up\s+)?epochs?\b", "count", 1, 10000),
    "steps": (H + r"\b(training\s+|warm-?up\s+|sampling\s+|denoising\s+)?(steps?(?!\s*sizes?\b)|iterations?|iters?)\b", "count", 1, 1e7),
    "dims": (H + r"\b(hidden (dimension|size|dim)|embedding (dimension|size)|LoRA rank|rank|patch size|beam size|"
             r"number of (heads|layers|blocks|tokens|queries))\b", "count", 1, 1e5),
    "wd": (H + r"\bweight[- ]decay\b", "nonneg", 0, 0.5),
    "momentum": (H + r"\bmomentum\b", "unit", 0.5, 1.0),
    "beta": (r"^β[12]$|^beta[12]$", "unit", 0.5, 1.0),
    "ema": (H + r"\bEMA (rate|decay)\b", "unit", 0.9, 1.0),
    "ratio": (H + r"\b(dropout( rate)?|drop[- ]path( rate)?|mask(ing)? ratio|probability|label smoothing)\b", "unit", 0,
              0.95),
    "temperature": (H + r"\btemperature\b", "nonneg", 0, 100),
    "guidance": (H + r"\b(classifier-free )?guidance (scale|weight)\b", "nonneg", 0, 30),
}


def hparam_family(name):
    for fam, spec in HPARAMS.items():
        if re.search(spec[0], name.strip()):
            return fam, spec
    return None, None


SCHEDULE = re.compile(r"(?i)cosine|linear|step|exponential|polynomial|constant|annealing")
SCI = re.compile(r"^\s*(\d+(?:\.\d+)?)?\s*(?:[×x]\s*)?10\s*[-−]\s*(\d+)\s*$|^\s*(\d+(?:\.\d+)?)e([-−+]?\d+)\s*$")


def parse_hvalue(v):
    v = _norm_num(v).replace("·", "×")
    if re.match(r"^\d+(\.\d+)?\s*%$", v):
        return float(v.rstrip("% ")) / 100, True
    m = SCI.match(v)
    if m:
        if m.group(2):
            return float(m.group(1) or 1) * 10 ** -int(m.group(2)), True
        return float(m.group(3)) * 10 ** int(m.group(4).replace("−", "-")), True
    m = re.match(r"^([-−]?\d+(?:,\d{3})*(?:\.\d+)?)\s*([kKM])?$", v)
    if not m:
        return None, False
    x = float(m.group(1).replace(",", "").replace("−", "-")) * {"k": 1e3, "K": 1e3, "M": 1e6, None: 1}[m.group(2)]
    return x, "." in m.group(1)


def judge_hparam(name, value):
    fam, spec = hparam_family(name)
    x, frac = parse_hvalue(value)
    if fam == "lr" and SCHEDULE.search(value):
        return "COMPATIBLE"
    if fam is not None and is_nonfinite(value):
        return "INCOMPATIBLE"
    if x is None and not re.search(r"\d", value):
        return None                      # a non-numeric value that is no schedule: not a setting pair
    if fam is None or x is None:
        return "UNKNOWN"
    kind, lo, hi = spec[1], spec[2], spec[3]
    if kind == "count":
        if x <= 0 or (x != int(x)):
            return "INCOMPATIBLE"
        return "UNUSUAL" if not (lo <= x <= hi) else "COMPATIBLE"
    if kind == "unit":
        if x < 0 or x > 1:
            return "INCOMPATIBLE"
        return "UNUSUAL" if not (lo <= x <= hi) else "COMPATIBLE"
    if kind == "lr":
        if x <= 0:
            return "INCOMPATIBLE"
        return "UNUSUAL" if not (lo <= x <= hi) else "COMPATIBLE"
    if x < 0:
        return "INCOMPATIBLE"
    return "UNUSUAL" if not (lo <= x <= hi) else "COMPATIBLE"


# ---------------------------------------------------------------- optimizer x hyperparameter
ADAM = re.compile(r"(?i)^(R|N)?Adam(W|ax)?$|^AdaBelief$|^LAMB$")
SGD = re.compile(r"(?i)^SGD$|^stochastic gradient descent$")
ADAM_ONLY = re.compile(r"^β[12]$|^beta[12]$|^(?i:epsilon|ε)$")
SGD_ONLY = re.compile(r"(?i)\bnesterov\b")
SHARED = re.compile(r"(?i)\b(learning rates?|lr|weight[- ]decay)\b")


def judge_optimizer(opt, hp):
    opt, hp = opt.strip(), hp.strip()
    is_adam, is_sgd = bool(ADAM.match(opt)), bool(SGD.match(opt))
    if not (is_adam or is_sgd):
        return "UNKNOWN"
    if SHARED.search(hp):
        return "COMPATIBLE"
    if ADAM_ONLY.search(hp):
        return "COMPATIBLE" if is_adam else "INCOMPATIBLE"
    if SGD_ONLY.search(hp):
        return "COMPATIBLE" if is_sgd else "INCOMPATIBLE"
    if re.search(r"(?i)\bmomentum\b", hp):
        return "COMPATIBLE" if is_sgd else "UNUSUAL"
    return None  # not an optimizer hyperparameter: no pair


# ---------------------------------------------------------------- dataset x metric (task families)
TASK = {  # coarse groups only: metrics inside a group are often shared across tasks (F1 / IoU / AP on COCO)
    "accuracy": "recognition", "prf": "recognition", "detection": "recognition", "overlap": "recognition",
    "clip": "image", "is": "image", "ssim": "image", "lpips": "image", "psnr": "image", "fid": "image",
    "error": "geometry", "text": "text", "cost": "cost"}
