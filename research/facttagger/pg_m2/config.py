"""Configuration: defaults < config file (YAML/JSON) < CLI --set key=value."""
import copy
import json
import os

DEFAULTS = {
    # ------------------------------------------------------------------ paths
    "paths": {
        # Each entry may be a folder that contains <paper_id>/ner/<paper_id>_ner.json|csv
        # (or any nesting: files are found recursively by suffix).
        "ner_dirs": ["/kaggle/input/CHANGE_ME_NER"],
        "re_dirs": ["/kaggle/input/CHANGE_ME_RE"],
        "fact_dirs": ["/kaggle/input/CHANGE_ME_FACT"],
        "dic_dir": "/kaggle/input/CHANGE_ME_DIC/DIC",
        # Optional human-reviewed set in the SAME per-paper format (ner/re/fact).
        # Papers found here are removed from training and used as the gold test.
        "gold_dirs": [],
        # Optional JSON {"train":[paper_id...],"val":[...],"test":[...]}
        "split_file": "",
        # Optional folders with the original PDFs (only for the page figure in the report)
        "pdf_dirs": [],
        "work_dir": "/kaggle/working/pg_m2_work",
        "output_dir": "/kaggle/working/model",
        "zip_path": "/kaggle/working/PG_MODEL2_LUKE.zip",
    },
    # ------------------------------------------------------------------ base model
    "base_model": "studio-ousia/luke-large",
    "seed": 42,
    "num_workers_prepare": 4,
    "num_workers_loader": 2,
    "max_papers": 0,             # 0 = all (use small numbers for a smoke test)
    "split_ratio": [0.8, 0.1, 0.1],
    "time_budget_hours": 11.0,   # Kaggle session is 12 h; leave margin for eval/zip
    "save_dtype": "fp16",
    "force_retrain": False,      # run_all: a model already saved in output_dir/{ner,re} is not retrained        # fp16 halves model.safetensors; weights are cast back on load
    # ------------------------------------------------------------------ NER
    "ner": {
        "base_model": "",              # optional override, e.g. studio-ousia/luke-large-finetuned-conll-2003
        "max_seq_len": 320,
        "window_stride_words": 48,     # overlap between consecutive windows
        "max_span_words": 8,
        "max_entities": 96,            # entity tokens per forward (LUKE entity slots)
        "neg_window_keep": 0.35,       # keep this fraction of windows without any entity
        "random_neg_spans": 24,
        "epochs": 4,
        "batch_size": 8,
        "grad_accum": 2,
        "lr_encoder": 1.5e-5,
        "lr_head": 1e-4,
        "llrd": 0.9,                   # layer-wise LR decay
        "weight_decay": 0.01,
        "warmup_ratio": 0.06,
        "dropout": 0.1,
        "bio_loss_weight": 0.5,
        "label_smoothing": 0.0,
        "grad_ckpt": True,
        "fp16": True,
        "eval_every_epoch": True,
        "proposal_min_prob": 0.04,     # BIO marginal needed for a span to be proposed
        "max_candidates_per_window": 160,
        "infer_batch_size": 16,
        "bio_mix": 0.25,               # final span prob = 0.75 * LUKE span classifier + 0.25 * BIO span prob
        "review_band": 0.1,            # entity needs_review if prob < threshold + band
        "eval_max_papers": 30,         # val papers used for the per-epoch model selection
        "save_resume": True,
        "eval_reserve_min": 30,
        "review_needs_weight": 0.6,    # weight of silver entities marked needs_review
        "rejected_weight": 1.0,        # weight of teacher hard negatives
    },
    # ------------------------------------------------------------------ RE + FACT
    "re": {
        "base_model": "",              # optional override, e.g. studio-ousia/luke-large-finetuned-tacred
        "max_seq_len": 448,
        "max_cands_per_type": 20,
        "page_window": 1,              # candidates from page-1 .. page+window
        "paper_level_cands": 2,        # most frequent names of each type (paper default)
        "max_values_per_paper": 48,    # VALUEs sampled per paper per epoch (re-drawn each epoch); 0 = all
        "main_ratio": 0.4,             # share of the 512 tokens for the window around the VALUE
        "snippet_words": 5,            # words kept left/right of a far-away candidate
        "epochs": 4,
        "batch_size": 4,
        "grad_accum": 4,
        "lr_encoder": 1.2e-5,
        "lr_head": 1.5e-4,
        "llrd": 0.9,
        "weight_decay": 0.01,
        "warmup_ratio": 0.06,
        "dropout": 0.1,
        "role_loss_weight": 0.5,
        "fact_loss_weight": 1.0,
        "re_loss_weight": 1.0,
        "grad_ckpt": True,
        "fp16": True,
        "infer_batch_size": 8,
        "eval_max_papers": 30,
        "save_resume": True,
        "eval_reserve_min": 20,
        "review_weight": 0.6,
        "min_fact_slot_conf": 0.35,    # FACT slots below this confidence are not used as targets
    },
    # ------------------------------------------------------------------ FACT assembly
    "fact": {
        "target_precision_complete": 0.95,
        "review_band": 0.15,
        "result_roles": ["absolute_result", "relative_change"],
    },
    "eval": {"bootstrap": 1000},
}


def deep_update(base, upd):
    for k, v in upd.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            deep_update(base[k], v)
        else:
            base[k] = v
    return base


def _parse_value(v):
    try:
        return json.loads(v)
    except Exception:
        return v


def load_config(path=None, overrides=None):
    cfg = copy.deepcopy(DEFAULTS)
    if path:
        with open(path, encoding="utf-8") as f:
            if path.endswith((".yaml", ".yml")):
                import yaml
                deep_update(cfg, yaml.safe_load(f) or {})
            else:
                deep_update(cfg, json.load(f))
    for item in overrides or []:
        key, _, val = item.partition("=")
        node = cfg
        parts = key.split(".")
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node[parts[-1]] = _parse_value(val)
    for k in ("ner_dirs", "re_dirs", "fact_dirs", "gold_dirs"):
        if isinstance(cfg["paths"].get(k), str):
            cfg["paths"][k] = [cfg["paths"][k]] if cfg["paths"][k] else []
    return cfg


def save_config(cfg, path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
