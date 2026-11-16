"""Words the checker needs to recognise: metrics, splits, settings (hyper-parameters), datasets, "our method".

The lists cover the AI papers PaperGuard is scoped to. Each paper adds its own words on top: the column headers of
its tables (metric acronyms such as RPR, MRFR), its acronym definitions ("mean reciprocal rank (MRR)"), and the
names of its rows (models) and dataset groups. Keys are normalised with `norm()`.
"""
from __future__ import annotations

import re
import unicodedata


def norm(text: str | None) -> str:
    """Compare-key for names: case, accents, spaces, hyphens and underscores do not matter ("CIFAR-10" == "cifar10")."""
    t = unicodedata.normalize("NFKD", text or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = t.replace("‐", "-").replace("–", "-").replace("−", "-")
    return re.sub(r"[\s\-_‐.,:;'’`*†‡§¶∗⋆]+", "", t)


# canonical metric key -> regex of its surface forms (matched case-insensitively on word boundaries)
METRICS: dict[str, str] = {
    "top1_accuracy": r"top[- ]?1(?:[- ]acc(?:uracy)?)?",
    "top5_accuracy": r"top[- ]?5(?:[- ]acc(?:uracy)?)?",
    "balanced_accuracy": r"balanced[- ]accuracy",
    "accuracy": r"acc(?:uracy|uracies)?\.?|classification accuracy|test accuracy|overall accuracy|OA",
    "macro_f1": r"macro[- ]?(?:averaged[- ])?f1(?:[- ]score)?|f1[- ]macro|macro[- ]f",
    "micro_f1": r"micro[- ]?(?:averaged[- ])?f1(?:[- ]score)?|f1[- ]micro",
    "weighted_f1": r"weighted[- ]f1(?:[- ]score)?",
    "f1": r"f1(?:[- ]?score|[- ]?measure)?|f[- ]?score|f[- ]?measure|f₁",
    "precision": r"precision|prec\.?",
    "recall": r"recall|sensitivity|true positive rate|TPR",
    "specificity": r"specificity|true negative rate|TNR",
    "auc": r"(?:roc[- ]?)?auc(?:[- ]?roc)?|auroc|area under (?:the )?(?:roc )?curve",
    "auprc": r"auprc|pr[- ]?auc|average precision score",
    "map50": r"map@?0?\.5|map50|ap@?0?\.5|ap50",
    "map75": r"map@?0?\.75|map75|ap75",
    "map": r"m?ap|mean average precision|average precision",
    "miou": r"miou|mean iou|mean intersection[- ]over[- ]union",
    "iou": r"iou|intersection[- ]over[- ]union|jaccard(?: index)?",
    "dice": r"dice(?:[- ](?:score|coefficient))?|dsc",
    "bleu": r"bleu(?:[- ]?[1-4])?",
    "rouge_l": r"rouge[- ]?l",
    "rouge_1": r"rouge[- ]?1",
    "rouge_2": r"rouge[- ]?2",
    "meteor": r"meteor",
    "cider": r"cider",
    "exact_match": r"exact[- ]match|EM",
    "perplexity": r"perplexity|ppl",
    "wer": r"word error rate|wer",
    "cer": r"character error rate|cer",
    "error_rate": r"error rate|top[- ]?1 error|err\.?",
    "mae": r"mae|mean absolute error",
    "mse": r"mse|mean squared error",
    "rmse": r"rmse|root mean squared? error",
    "mape": r"mape",
    "r2": r"r2|r²|r-squared|coefficient of determination",
    "psnr": r"psnr",
    "ssim": r"ssim",
    "lpips": r"lpips",
    "fid": r"fid|fréchet inception distance",
    "mcc": r"mcc|matthews correlation",
    "kappa": r"(?:cohen'?s )?kappa",
    "ndcg": r"ndcg(?:@\d+)?",
    "mrr": r"mrr|mean reciprocal rank",
    "hit_rate": r"hit(?:s|[- ]?rate)?@\d+|hr@\d+",
    "recall_at_k": r"recall@\d+|r@\d+",
    "success_rate": r"success rate|sr",
    "eer": r"eer|equal error rate",
    "coverage": r"(?:pooled |test |answer |selective )?coverage",
}
# metrics reported either as a fraction (0.923) or a percentage (92.3): compared on the percent scale
RATIO_METRICS = {"top1_accuracy", "top5_accuracy", "balanced_accuracy", "accuracy", "macro_f1", "micro_f1",
                 "weighted_f1", "f1", "precision", "recall", "specificity", "auc", "auprc", "map50", "map75", "map",
                 "miou", "iou", "dice", "bleu", "rouge_l", "rouge_1", "rouge_2", "meteor", "exact_match", "wer",
                 "cer", "error_rate", "success_rate", "coverage", "hit_rate", "recall_at_k", "ndcg", "eer", "mape"}
# short forms that are ordinary words or letters elsewhere: only accepted in table headers, never in running text
HEADER_ONLY = {"OA", "EM", "SR", "err.", "Err.", "AP", "prec.", "acc.", "Acc."}

_METRIC_RES = [(k, re.compile(rf"(?<![\w@]){v}(?![\w@])", re.I)) for k, v in METRICS.items()]
_UPPER_ONLY = {"OA", "EM", "SR", "TPR", "TNR", "AP"}


def metric_mentions(text: str, header: bool = False):
    """[(start, end, key, surface)] longest-first, without overlaps."""
    found = []
    for key, rx in _METRIC_RES:
        for m in rx.finditer(text):
            surf = m.group(0)
            if surf.upper() in _UPPER_ONLY and surf != surf.upper():
                continue                                 # "ap" / "em" as plain words
            if not header and surf in HEADER_ONLY:
                continue
            if key in ("map", "map50", "map75") and surf.lower() in ("map", "ap", "ap50", "ap75", "map50", "map75") \
                    and not re.match(r"m?AP|MAP", surf):
                continue                                 # "feature map", "ap" are not mean average precision
            found.append((m.start(), m.end(), key, surf))
    found.sort(key=lambda t: (t[0], -(t[1] - t[0])))
    out, last = [], -1
    for t in found:
        if t[0] >= last:
            out.append(t)
            last = t[1]
    return out


SPLITS = {
    "test": r"test(?:ing)?(?:[- ]set|[- ]split)?|held[- ]out|evaluation set",
    "val": r"val(?:idation)?(?:[- ]set|[- ]split)?|dev(?:elopment)?(?:[- ]set)?",
    "train": r"train(?:ing)?(?:[- ]set|[- ]split)",
}
_SPLIT_RES = [(k, re.compile(rf"\b(?:{v})\b", re.I)) for k, v in SPLITS.items()]


def split_mentions(text: str):
    out = []
    for key, rx in _SPLIT_RES:
        for m in rx.finditer(text):
            out.append((m.start(), m.end(), key, m.group(0)))
    return sorted(out)


# hyper-parameters / experimental settings that should not change silently between sections
SETTINGS: dict[str, str] = {
    "learning_rate": r"(?:initial |base |peak )?learning[- ]rates?|\blr\b",
    "epochs": r"epochs?",
    "batch_size": r"(?:mini[- ]?)?batch[- ]?sizes?",
    "weight_decay": r"weight[- ]decay",
    "momentum": r"momentum",
    "dropout": r"dropout(?:[- ]rate)?",
    "iterations": r"(?:training )?iterations|training steps",
    "folds": r"folds?(?= cross)|[- ]fold cross[- ]validation",
    "seed_runs": r"(?:random )?seeds|independent runs|runs",
}
_SETTING_RES = [(k, re.compile(rf"\b(?:{v})\b", re.I)) for k, v in SETTINGS.items()]


def setting_mentions(text: str):
    out = []
    for key, rx in _SETTING_RES:
        for m in rx.finditer(text):
            out.append((m.start(), m.end(), key, m.group(0)))
    return sorted(out)


# well-known datasets of the AI venues PaperGuard sees; a paper's own dataset names are added from its tables/text
DATASETS = [
    "MNIST", "Fashion-MNIST", "EMNIST", "KMNIST", "SVHN", "CIFAR-10", "CIFAR-100", "CIFAR10", "CIFAR100", "STL-10",
    "Tiny-ImageNet", "TinyImageNet", "ImageNet", "ImageNet-1K", "ImageNet-21K", "ImageNet-C", "ImageNet-R",
    "ImageNet-A", "ImageNet-Sketch", "Places365", "CUB-200", "CUB-200-2011", "CUB", "Stanford Cars", "FGVC-Aircraft",
    "Oxford Flowers", "Flowers-102", "Oxford-IIIT Pets", "Food-101", "DTD", "EuroSAT", "Caltech-101", "Caltech-256",
    "COCO", "MS-COCO", "MS COCO", "Pascal VOC", "PASCAL VOC", "VOC2007", "VOC2012", "LVIS", "Objects365",
    "Open Images", "Cityscapes", "ADE20K", "ADE20k", "KITTI", "nuScenes", "Waymo", "SemanticKITTI", "ScanNet",
    "ShapeNet", "ModelNet40", "ModelNet", "S3DIS", "NYUv2", "NYU Depth V2", "CelebA", "CelebA-HQ", "FFHQ", "LSUN",
    "AFHQ", "DIV2K", "Set5", "Set14", "BSD100", "Urban100", "Manga109", "Kinetics", "Kinetics-400", "UCF101",
    "HMDB51", "Something-Something", "AVA", "MOT17", "MOT20", "DAVIS", "YouTube-VOS", "LFW", "MegaFace",
    "VGGFace2", "Market-1501", "DukeMTMC", "Office-31", "Office-Home", "VisDA", "DomainNet", "PACS", "VLCS",
    "MIMIC-III", "MIMIC-IV", "ChestX-ray14", "CheXpert", "ISIC", "BraTS", "LIDC-IDRI", "KiTS", "ACDC", "Synapse",
    "GLUE", "SuperGLUE", "SQuAD", "SQuAD 2.0", "SQuAD2.0", "MNLI", "SNLI", "SST-2", "SST-5", "IMDB", "Yelp",
    "AG News", "AGNews", "DBpedia", "TREC", "CoNLL-2003", "CoNLL03", "OntoNotes", "WikiText-103", "WikiText-2",
    "Penn Treebank", "PTB", "WMT14", "WMT16", "WMT19", "IWSLT", "CNN/DailyMail", "CNN/DM", "XSum", "MS MARCO",
    "Natural Questions", "TriviaQA", "HotpotQA", "MMLU", "GSM8K", "HumanEval", "MBPP", "BoolQ", "RACE", "ARC",
    "HellaSwag", "WinoGrande", "LibriSpeech", "Common Voice", "TIMIT", "VCTK", "AudioSet", "ESC-50",
    "MovieLens", "MovieLens-1M", "Amazon", "Netflix", "Cora", "Citeseer", "PubMed", "OGB", "ogbn-arxiv",
    "ogbn-products", "Reddit", "PPI", "QM9", "ZINC", "MiniHack", "Atari", "MuJoCo", "D4RL", "Procgen", "NetHack",
    "UCI", "Iris", "IRIS", "Adult", "Titanic", "Covertype", "Higgs", "ETTh1", "ETTh2", "ETTm1", "ETTm2",
    "Electricity", "Traffic", "Weather", "Exchange", "ILI", "M4", "UEA", "UCR", "Visual Genome", "Flickr30k",
    "Flickr8k", "VQA", "VQAv2", "GQA", "RefCOCO", "NoCaps", "TextVQA", "ScienceQA", "SemEval",
]
DATASET_KEYS = {norm(d): d for d in DATASETS}

DATASET_HEADER_RE = re.compile(r"^(?:data\s?sets?|benchmarks?|corpus|corpora|domains?|tasks?)$", re.I)
MODEL_HEADER_RE = re.compile(r"^(?:methods?|models?|approach(?:es)?|baselines?|algorithms?|architectures?|"
                             r"networks?|backbones?|systems?|frameworks?|techniques?|strategies|strategy|"
                             r"perturbation reduction method|classifiers?|detectors?)$", re.I)

# "our method" in running text
OURS_RE = re.compile(
    r"\b(?:our(?:s|\s+(?:proposed\s+)?(?:method|model|approach|framework|network|system|algorithm|technique|"
    r"solution|pipeline|architecture|classifier|detector|strategy))|the\s+proposed\s+(?:method|model|approach|"
    r"framework|network|system|algorithm|technique|solution|pipeline|architecture|scheme|strategy)|"
    r"proposed\s+(?:method|model|approach|framework))\b", re.I)
WE_RESULT_RE = re.compile(r"\bwe\s+(?:achieve|obtain|attain|reach|get|report|observe)s?\b", re.I)
OURS_LABEL_RE = re.compile(r"\(?\bours\b\)?|\bproposed\b|\bour\b", re.I)
PROPOSED_NAME_RE = re.compile(
    r"\b(?:propose|present|introduce|develop|design|name|call|dub|term)(?:s|d|ed)?\b[^.;]{0,90}?"
    r"(?:\b(?:named|called|dubbed|termed|coined)\s+|,\s*|\b(?:a|an|the)\s+(?:novel\s+|new\s+)?)"
    r"(?P<name>[A-Z][A-Za-z0-9]*(?:[-‐][A-Za-z0-9]+)*)"
    r"(?=\s*(?:\(|,|\.|:|;|\bwhich\b|\bthat\b|\bfor\b|\bto\b|\bthat\b|$|\s))")
ACRONYM_DEF_RE = re.compile(r"(?P<long>(?:[A-Za-z][\w-]*\s+){1,6}?)\((?P<short>[A-Z][A-Za-z0-9@-]{1,9})\)")

# words that make a value a change between two systems, not a result of one
RELATIVE_BEFORE = re.compile(
    r"(?:\bby|\bimprov\w*|\bgains?|\bincreas\w*|\bdecreas\w*|\bdrops?|\bdropped|\bboost\w*|\boutperform\w*|"
    r"\bmargin\s+of|\bmargins?|\breduc\w*\s+by|\bhigher\s+by|\blower\s+by|\bup\s+to|\bdifference\s+of|[+↑↓Δ])\s*(?:of\s+)?(?:about\s+|around\s+|approximately\s+|nearly\s+|only\s+|over\s+|roughly\s+)?$",
    re.I)
# "the accuracy drops between 9.6% (Pubmed) and 22.5% (Cora)": both ends of the range are changes
RELATIVE_RANGE = re.compile(r"\b(?:drops?|dropped|decreas\w*|increas\w*|improv\w*|gains?|degrad\w*|reduc\w*)\s+"
                            r"(?:of\s+|by\s+)?(?:between|from)\b(?:[^.;]|\.\d){0,50}$", re.I)
RELATIVE_AFTER = re.compile(r"^\s*(?:%\s*)?(?:higher|lower|better|worse|more|less|improvement|gain|increase|"
                            r"decrease|drop|reduction|points?|pp\b|relative|absolute|over|than|faster|slower)\b", re.I)
BOUND_BEFORE = [
    (">=", re.compile(r"(?:\bover|\bmore\s+than|\babove|\bat\s+least|\bexceed\w*|\bgreater\s+than|\bbeyond|[>≥])\s*$", re.I)),
    ("<=", re.compile(r"(?:\bunder|\bbelow|\bless\s+than|\bat\s+most|\bup\s+to|\bwithin|[<≤])\s*$", re.I)),
    ("~", re.compile(r"(?:\babout|\baround|\bapproximately|\bapprox\.?|\bnearly|\balmost|\broughly|\bclose\s+to|"
                     r"\bon\s+the\s+order\s+of|[~∼≈])\s*$", re.I)),
]
AGGREGATE_BEFORE = re.compile(r"\b(?:average|averaged|mean|avg\.?|median|best|maximum|max|highest|top|peak|overall|"
                              r"lowest|minimum|min|worst)\b[^.,;]{0,25}$", re.I)

# "a 5.9% and 5.8% increase": the word after the last value of a list applies to every value
LIST_TAIL = re.compile(r"^(?:\s*(?:,|and|or)\s*[-+]?\d+(?:\.\d+)?\s*%?)+")
