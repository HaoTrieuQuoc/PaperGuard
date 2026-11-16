"""Model 2 (PG_M2_LUKE) chạy ngay trong PaperGuard: nạp 1 lần, mỗi bài gọi run_paper."""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path
import torch

_ENGINE = None
_LOCK = threading.Lock()


class Model2Engine:
    def __init__(self, model_dir: str, device: str = "auto"):
        md = str(Path(model_dir).resolve())
        code = os.path.join(md, "code")
        if code not in sys.path:
            sys.path.insert(0, code)
        from pg_m2.config import load_config
        from pg_m2.dic import Dictionary, build_extractors
        from pg_m2.modeling import load_model
        from pg_m2.tokenization import WordTokenizer, load_tokenizer

        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.device = torch.device(device)
        cfg_path = os.path.join(md, "pipeline_config.json")
        self.cfg = load_config(cfg_path if os.path.exists(cfg_path) else None, [])
        self.dic = Dictionary(os.path.join(md, "dic"))
        self.ext = build_extractors(self.dic)
        # Model 2 được lưu bằng transformers 5 (chỉ có tokenizer.json); .venv dùng transformers 4.x cho LayoutNet
        # nên đọc bản tokenizer đã chuyển sang định dạng 4.x (vocab.json, merges.txt, entity_vocab.json)
        tok_dir = os.path.join(md, "ner", "tok_hf4")
        self.wt = WordTokenizer(load_tokenizer(tok_dir if os.path.isdir(tok_dir) else os.path.join(md, "ner")))
        self.ner, ner_h = load_model(os.path.join(md, "ner"), self.device)
        self.re, re_h = load_model(os.path.join(md, "re"), self.device)
        self.wt.set_vocab_size(self.ner.luke.config.vocab_size)
        self.thr = {"ner": ner_h.get("thresholds", {}), "re": re_h.get("thresholds", {})}
        self.max_mention = ner_h.get("max_mention_length", 30)

    def predict(self, words_csv: str, out_dir: str, paper_id: str) -> None:
        import torch
        from pg_m2.adapters import paper_from_csv
        from pg_m2.predict import run_paper, write_outputs

        paper = paper_from_csv(words_csv, paper_id)
        with torch.no_grad():
            recs, rels, facts, groups, _ = run_paper(paper, self.ner, self.re, self.wt, self.cfg, self.dic,
                                                     self.ext, self.thr, self.device, self.max_mention)
        write_outputs(out_dir, paper, recs, rels, facts, groups,
                      {"input": os.path.basename(words_csv), "input_kind": "word_table_csv"})


def get_engine(cfg: dict):
    """Model2Engine theo platform.yaml (consistency.model2), hoặc None nếu tắt/không nạp được."""
    global _ENGINE
    m = (cfg or {}).get("model2") or {}
    if not m.get("enabled") or not m.get("model_dir"):
        return None
    with _LOCK:
        if _ENGINE is None:
            md = m["model_dir"]
            if not os.path.isabs(md):
                md = str(Path(__file__).resolve().parents[3] / md)     # tính từ platform/backend/
            _ENGINE = Model2Engine(md, m.get("device", "auto"))
        return _ENGINE