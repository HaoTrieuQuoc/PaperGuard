"""FactTagger (PG_M2_LUKE) chạy ngay trong PaperGuard: nạp 1 lần, mỗi bài gọi run_paper."""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path
import torch

_ENGINE = None
_LOCK = threading.Lock()
_GPU_LOCK = threading.Lock()      # one paper at a time on the GPU


class FactTaggerEngine:
    def __init__(self, model_dir: str, device: str = "auto", fp16: bool = True):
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
        # FactTagger được lưu bằng transformers 5 (chỉ có tokenizer.json); .venv dùng transformers 4.x cho LayoutNet
        # nên đọc bản tokenizer đã chuyển sang định dạng 4.x (vocab.json, merges.txt, entity_vocab.json)
        tok_dir = os.path.join(md, "ner", "tok_hf4")
        self.wt = WordTokenizer(load_tokenizer(tok_dir if os.path.isdir(tok_dir) else os.path.join(md, "ner")))
        # LUKE-large x2 in fp32 = ~3.3 GB VRAM, which does not fit next to LayoutNet on a 4 GB GPU.
        # Load on CPU, cast to fp16, then move: ~1.7 GB on GPU and ~30 s per paper.
        self.fp16 = fp16 and self.device.type == "cuda"
        self.ner, ner_h = self._load(load_model, os.path.join(md, "ner"))
        self.re, re_h = self._load(load_model, os.path.join(md, "re"))
        self.wt.set_vocab_size(self.ner.luke.config.vocab_size)
        self.thr = {"ner": ner_h.get("thresholds", {}), "re": dict(re_h.get("thresholds", {}))}
        # PaperGuard only links VALUEs of body text (table values are read by the table reader). Thresholds tuned on
        # hand-labelled text sentences (re/text_thresholds.json, if shipped with the model) replace the ones the
        # trainer picked on auto-labelled validation data, which leave most text values unlinked.
        tt = os.path.join(md, "re", "text_thresholds.json")
        if os.path.exists(tt):
            import json
            for t, v in json.load(open(tt, encoding="utf-8")).items():
                self.thr["re"][f"re:{t}"] = float(v)
        self.max_mention = ner_h.get("max_mention_length", 30)

    def _load(self, load_model, path):
        model, head = load_model(path, "cpu")
        if self.fp16:
            model.half()
        return model.to(self.device).eval(), head

    def predict(self, words_csv: str, out_dir: str, paper_id: str) -> None:
        import torch
        from pg_m2.adapters import paper_from_csv
        from pg_m2.predict import run_paper, write_outputs

        import pg_m2.predict as P

        paper = paper_from_csv(words_csv, paper_id)
        amp = torch.autocast("cuda", dtype=torch.float16) if self.fp16 else torch.autocast("cpu", enabled=False)
        with torch.no_grad(), amp, _GPU_LOCK:
            orig = P.re_score_paper
            P.re_score_paper = _fast_re_score_paper      # same decoding, fewer and denser forward passes
            try:
                recs, rels, facts, groups, _ = run_paper(paper, self.ner, self.re, self.wt, self.cfg, self.dic,
                                                         self.ext, self.thr, self.device, self.max_mention)
            finally:
                P.re_score_paper = orig
        write_outputs(out_dir, paper, recs, rels, facts, groups,
                      {"input": os.path.basename(words_csv), "input_kind": "word_table_csv"})


RE_BATCH = 16


def _fast_re_score_paper(model, paper, entities, wt, cfg, dic, ext, device, max_mention=30):
    """pg_m2.predict.re_score_paper with three speed-ups and the same per-VALUE decoding.

    * VALUEs inside tables are skipped: Consistency reads table cells with its own table reader (row, column,
      caption), so table facts are never used; they are ~70% of the VALUEs of a results-heavy paper.
    * Examples are built first and sorted by length, so each batch pads to similar lengths.
    * Bigger batches, and one device-to-host copy per batch.
    """
    import numpy as np
    import torch
    from pg_m2.data import collate_re
    from pg_m2.features import annotate_paper, build_re_example, paper_entity_index, value_allowed
    from pg_m2.text_utils import HEAD_TYPES

    cr = cfg["re"]
    annotate_paper(paper, dic, ext)
    eidx = paper_entity_index(paper, entities)
    layout = paper["words"]["layout"]
    values = [e for e in entities if e["type"] == "VALUE" and value_allowed(paper, e)
              and "table" not in str(layout[e["start"]])]
    exs = [(v, build_re_example(paper, v, eidx, wt, cr, targets=None, max_mention=max_mention)) for v in values]
    exs.sort(key=lambda x: len(x[1]["input_ids"]))
    res = {}
    T = len(HEAD_TYPES)
    for i0 in range(0, len(exs), RE_BATCH):
        chunk = exs[i0:i0 + RE_BATCH]
        batch = {k: v.to(device, non_blocking=True)
                 for k, v in collate_re([ex for _, ex in chunk], wt.pad, max_mention, with_labels=False).items()}
        logits, role = model(**batch)
        probs = logits.float().softmax(-1).cpu().numpy()
        rp = role.float().softmax(-1).cpu().numpy()
        for k, (v, ex) in enumerate(chunk):
            r = {"cand_ids": ex["cand_ids"], "cand_types": ex["cand_types"], "role": rp[k].tolist(),
                 "n_cands_total": ex["n_cands_total"]}
            for s_i, hs in enumerate(("re", "fact")):
                r[hs] = {}
                for t_i, t in enumerate(HEAD_TYPES):
                    pr = probs[k, s_i * T + t_i, :1 + len(ex["cand_ids"])]
                    order = np.argsort(-pr)
                    best = int(order[0])
                    alts = [(ex["cand_ids"][j - 1], float(pr[j])) for j in order[:4] if j > 0]
                    r[hs][t] = {"best": None if best == 0 else ex["cand_ids"][best - 1], "p_best": float(pr[best]),
                                "p_null": float(pr[0]), "alts": alts}
            res[v["id"]] = r
    return res


def get_engine(cfg: dict):
    """FactTaggerEngine theo platform.yaml (consistency.facttagger), hoặc None nếu tắt/không nạp được."""
    global _ENGINE
    m = (cfg or {}).get("facttagger") or {}
    md = os.environ.get("PAPERGUARD_FACTTAGGER_DIR") or m.get("model_dir")
    if not m.get("enabled") or not md:
        return None
    with _LOCK:
        if _ENGINE is None:
            if not os.path.isabs(md):
                md = str(Path(__file__).resolve().parents[3] / md)     # tính từ platform/backend/
            _ENGINE = FactTaggerEngine(md, m.get("device", "auto"), bool(m.get("fp16", True)))
        return _ENGINE