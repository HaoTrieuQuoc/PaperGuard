"""Shared setup for training / evaluation / inference entry points."""
import argparse
import json
import os
import time

import torch

from .config import load_config
from .dic import Dictionary, build_extractors
from .io_data import load_manifest, load_paper
from .tokenization import WordTokenizer, load_tokenizer


def base_args(desc):
    ap = argparse.ArgumentParser(description=desc)
    ap.add_argument("--config", default="")
    ap.add_argument("--set", nargs="*", default=[], help="overrides key.sub=value (JSON values)")
    ap.add_argument("--device", default="cuda:0" if torch.cuda.is_available() else "cpu")
    return ap


def setup(args):
    cfg = load_config(args.config or None, args.set)
    os.makedirs(cfg["paths"]["work_dir"], exist_ok=True)
    deadline = float(os.environ.get("PG_DEADLINE", time.time() + cfg["time_budget_hours"] * 3600))
    return cfg, deadline


def load_resources(cfg, tokenizer_src=None):
    dic = Dictionary(cfg["paths"]["dic_dir"])
    ext = build_extractors(dic)
    tok = load_tokenizer(tokenizer_src or cfg["base_model"])
    wt = WordTokenizer(tok)
    return dic, ext, tok, wt


def load_split(cfg, name, max_n=0, need=None):
    man = load_manifest(cfg)
    ids = man["splits"].get(name, [])
    if need:
        ids = [p for p in ids if man["papers"].get(p, {}).get(need)]
    if max_n:
        ids = ids[:max_n]
    return {pid: load_paper(cfg, pid) for pid in ids}


def write_json(obj, path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


def read_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)
