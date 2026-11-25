"""LayoutNet v2 inference for a whole paper, tuned for latency.

Speed-ups over the per-page demo script:
- the model is loaded once and kept on the GPU in fp16 (CPU fallback in fp32);
- all pages of a paper are tokenised in one batched call and every 512-token chunk of the paper goes
  through the model in large batches instead of one chunk at a time;
- page images arrive already at 224 x 224 (rendered by the parser) and are normalised on the device.

``RemoteLayoutEngine`` sends the same page records to another PaperGuard instance's ``/v1/layout``
endpoint, so the model can later live on a cloud GPU without touching the rest of the pipeline.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

os.environ.setdefault("USE_TF", "0")  # transformers must not probe a (possibly broken) TensorFlow install

import numpy as np
import torch

from .features import (CLASS_NAMES, MAX_BLOCKS, MAX_LEN, chunk_page, docpos_id, norm_boxes, word_features)

torch.backends.mha.set_fastpath_enabled(False)  # the fast path mishandles the float attention bias (NaN)


def _cpu_supports_bf16() -> bool:
    """Use BF16 autocast on CPU when Intel AMX / AVX512-BF16 is available (e.g. AWS c7i Sapphire Rapids)."""
    try:
        return bool(torch.backends.mkldnn.is_available() and getattr(torch.cpu, "_is_avx512_bf16_supported", lambda: False)())
    except Exception:
        return False


class LayoutEngine:
    def __init__(self, checkpoint: str, device: str = "auto", fp16: bool = True, batch_size: int = 8,
                 fast_attention: bool = True):
        from transformers import LayoutLMv3TokenizerFast

        from . import fast_attention as fa
        from .model import PGLayoutNet

        fa.enable(fast_attention)
        self._fa = fa
        self.fast_attention = fast_attention

        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.device = torch.device(device)
        self.fp16 = fp16 and self.device.type == "cuda"
        self.bf16_cpu = self.device.type == "cpu" and _cpu_supports_bf16()
        self.batch_size = batch_size
        t0 = time.time()
        self.tok = LayoutLMv3TokenizerFast.from_pretrained(checkpoint)
        # private copy of the Rust tokenizer: calling the HF wrapper with truncation/padding rewrites the shared
        # backend's settings, which would silently cut every later page at 512 tokens
        from tokenizers import Tokenizer

        self._rust = Tokenizer.from_str(self.tok._tokenizer.to_str())
        self._rust.no_truncation()
        self._rust.no_padding()
        model = PGLayoutNet.from_pretrained(checkpoint).eval()
        if self.fp16:
            model = model.half()
        self.model = model.to(self.device)
        if self.device.type == "cpu":
            torch.set_num_threads(max(1, os.cpu_count() or 2))
        self.load_seconds = time.time() - t0
        self.checkpoint = str(checkpoint)
        self._warmup()

    @property
    def info(self) -> dict:
        name = torch.cuda.get_device_name(self.device) if self.device.type == "cuda" else "CPU"
        return {"backend": "local", "device": str(self.device), "device_name": name, "fp16": self.fp16,
                "fast_attention": self.fast_attention, "batch_size": self.batch_size, "checkpoint": Path(self.checkpoint).name,
                "load_seconds": round(self.load_seconds, 2)}

    def _warmup(self):
        page = {"page": 1, "page_size": [612.0, 792.0], "words": ["Warm", "up"],
                "bboxes": [[72, 72, 100, 82], [102, 72, 120, 82]], "block_ids": [0, 0], "line_ids": [0, 0],
                "font_size": [10.0, 10.0], "bold": [0, 0], "italic": [0, 0], "font_id": [0, 0], "fonts": ["CMR10"],
                "regions": [], "image": np.full((224, 224, 3), 255, np.uint8)}
        self.predict([page], n_pages=1)

    # ------------------------------------------------------------------ inputs
    def _build_chunks(self, pages, n_pages):
        """All chunks of the paper as model-ready arrays.

        Pages are tokenised once with the Rust tokenizer (pre-split words, no special tokens); each chunk is then
        sliced out and wrapped as [CLS] tokens [SEP] with the word boxes, which is exactly what
        LayoutLMv3TokenizerFast produces (checked in tests) without its per-token Python loop.
        """
        prepared, items = [], []
        nonempty = [i for i, p in enumerate(pages) if p["words"]]
        encs = self._rust.encode_batch([pages[i]["words"] for i in nonempty], is_pretokenized=True,
                                                add_special_tokens=False) if nonempty else []
        tok_of = dict(zip(nonempty, encs))
        for i, p in enumerate(pages):
            w, h = p["page_size"]
            boxes = norm_boxes(p)
            blocks = np.asarray(p["block_ids"])
            if p["words"]:
                e = tok_of[i]
                word_ids = e.word_ids
                tok_ids = np.asarray(e.ids, dtype=np.int64)
                tok_word = np.asarray([-1 if x is None else x for x in word_ids], dtype=np.int64)
                feats = word_features(p, w, h)
                chunks = chunk_page(word_ids, blocks)
            else:
                tok_ids = tok_word = np.zeros(0, np.int64)
                feats, chunks = np.zeros((0, 7), np.int8), []
            prepared.append({"feats": feats, "boxes": boxes, "blocks": blocks, "chunks": chunks,
                             "tok_ids": tok_ids, "tok_word": tok_word, "docpos": docpos_id(p["page"], n_pages)})
            items += [(i, s, e) for s, e in chunks]
        n = len(items)
        input_ids = np.full((n, MAX_LEN), self.tok.pad_token_id, dtype=np.int64)
        bbox = np.zeros((n, MAX_LEN, 4), dtype=np.int64)
        att = np.zeros((n, MAX_LEN), dtype=np.int64)
        tok_word = np.full((n, MAX_LEN), -1, dtype=np.int64)      # chunk position -> word index in the page
        for k, (i, s, e) in enumerate(items):
            pp = prepared[i]
            sel = np.nonzero((pp["tok_word"] >= s) & (pp["tok_word"] < e))[0][:MAX_LEN - 2]
            m = len(sel)
            input_ids[k, 0] = self.tok.cls_token_id
            input_ids[k, 1:m + 1] = pp["tok_ids"][sel]
            input_ids[k, m + 1] = self.tok.sep_token_id
            bbox[k, 1:m + 1] = pp["boxes"][pp["tok_word"][sel]]
            att[k, :m + 2] = 1
            tok_word[k, 1:m + 1] = pp["tok_word"][sel]
        return prepared, items, {"input_ids": input_ids, "bbox": bbox, "attention_mask": att, "tok_word": tok_word}

    def _chunk_tensors(self, prepared, items, enc):
        n = len(items)
        style = np.zeros((n, MAX_LEN, 7), dtype=np.int64)
        block_index = np.full((n, MAX_LEN), -1, dtype=np.int64)
        block_boxes = np.zeros((n, MAX_BLOCKS, 4), dtype=np.float32)
        docpos = np.zeros(n, dtype=np.int64)
        local_maps = []
        for k, (i, s, e) in enumerate(items):
            pp = prepared[i]
            tw = enc["tok_word"][k]
            pos = np.nonzero(tw >= 0)[0]
            words = tw[pos]
            style[k, pos] = pp["feats"][words]
            bids = pp["blocks"][words]
            uniq, first = np.unique(bids, return_index=True)
            order = uniq[np.argsort(first)][:MAX_BLOCKS]            # slots in order of first appearance
            local = {int(b): j for j, b in enumerate(order)}
            block_index[k, pos] = [local.get(int(b), -1) for b in bids]
            seg = pp["blocks"][s:e]
            for bid, j in local.items():
                bx = pp["boxes"][s:e][seg == bid]
                block_boxes[k, j] = [bx[:, 0].min(), bx[:, 1].min(), bx[:, 2].max(), bx[:, 3].max()]
            docpos[k] = pp["docpos"]
            local_maps.append((tw, local))
        return style, block_index, block_boxes / 1000.0, docpos, local_maps

    # ------------------------------------------------------------------ run
    @torch.inference_mode()
    def predict(self, pages: list[dict], n_pages: int | None = None) -> dict:
        """Returns per-page word labels (after block vote), word confidences and block-head probabilities."""
        t0 = time.time()
        n_pages = n_pages or max((p["page"] for p in pages), default=1)
        prepared, items, enc = self._build_chunks(pages, n_pages)
        out_pages = []
        timings = {"prepare_ms": 0.0, "model_ms": 0.0, "post_ms": 0.0, "chunks": len(items)}
        if not items:
            for p in pages:
                out_pages.append({"labels": [], "labels_raw": [], "confidence": [], "block_probs": {}})
            return {"pages": out_pages, "timings": timings}
        style, block_index, block_boxes, docpos, local_maps = self._chunk_tensors(prepared, items, enc)
        dev, fdt = self.device, (torch.float16 if self.fp16 else torch.float32)
        images = np.stack([p["image"] for p in pages])                   # (P, 224, 224, 3) uint8
        img_t = torch.from_numpy(images).to(dev).permute(0, 3, 1, 2).to(fdt)
        img_t = (img_t / 255.0 - 0.5) / 0.5                                # LayoutLMv3: mean = std = 0.5
        page_of_chunk = torch.tensor([i for i, _, _ in items], device=dev)
        ids = torch.from_numpy(enc["input_ids"]).to(dev)
        bbox = torch.from_numpy(enc["bbox"]).to(dev)
        att = torch.from_numpy(enc["attention_mask"]).to(dev)
        style_t = torch.from_numpy(style).to(dev)
        bi_t = torch.from_numpy(block_index).to(dev)
        bb_t = torch.from_numpy(block_boxes).to(dev).to(fdt)
        dp_t = torch.from_numpy(docpos).to(dev)
        if dev.type == "cuda":
            torch.cuda.synchronize()
        t1 = time.time()
        # batch chunks of similar length and pad each batch only to its longest chunk (right padding, so the
        # first L positions hold everything); the attention mask makes the result independent of padding
        lengths = enc["attention_mask"].sum(1)
        order = np.argsort(-lengths, kind="stable")
        probs = torch.zeros((len(items), MAX_LEN, len(CLASS_NAMES)), device=dev)
        bprobs = torch.zeros((len(items), MAX_BLOCKS, len(CLASS_NAMES)), device=dev)
        for s in range(0, len(items), self.batch_size):
            idx = torch.from_numpy(order[s:s + self.batch_size]).to(dev)
            L = int(min(MAX_LEN, -(-int(lengths[order[s]]) // 8) * 8))
            self._fa.reset()
            with torch.amp.autocast("cpu", dtype=torch.bfloat16, enabled=self.bf16_cpu):
                logits, block_logits = self.model(ids[idx, :L], bbox[idx, :L], att[idx, :L], img_t[page_of_chunk[idx]],
                                                  style_t[idx, :L], bi_t[idx, :L], bb_t[idx], dp_t[idx])
            probs[idx, :L] = torch.softmax(logits.float(), -1)
            bprobs[idx] = torch.softmax(block_logits.float(), -1)
        probs = probs.cpu().numpy()
        bprobs = bprobs.cpu().numpy()
        t2 = time.time()

        word_probs = [np.zeros((len(p["words"]), len(CLASS_NAMES)), np.float32) for p in pages]
        seen = [np.zeros(len(p["words"]), bool) for p in pages]
        block_out = [dict() for _ in pages]
        for k, (i, s, e) in enumerate(items):
            tw, local = local_maps[k]
            pos = np.nonzero(tw >= 0)[0]
            words = tw[pos]
            first = np.r_[True, words[1:] != words[:-1]]                   # first sub-token of each word
            pos, words = pos[first], words[first]
            new = ~seen[i][words]
            seen[i][words[new]] = True
            word_probs[i][words[new]] = probs[k, pos[new]]
            seg = prepared[i]["blocks"][s:e]
            for bid, j in local.items():
                nw = int((seg == bid).sum())
                if bid not in block_out[i] or nw > block_out[i][bid][0]:
                    block_out[i][bid] = (nw, bprobs[k, j])
        for i, p in enumerate(pages):
            raw = word_probs[i].argmax(1) if len(p["words"]) else np.zeros(0, np.int64)
            final = raw.copy()
            blocks = prepared[i]["blocks"]
            for b in np.unique(blocks):                                    # block vote
                m = blocks == b
                final[m] = np.bincount(raw[m], minlength=len(CLASS_NAMES)).argmax()
            conf = word_probs[i][np.arange(len(raw)), raw] if len(raw) else np.zeros(0)
            out_pages.append({"labels": final.tolist(), "labels_raw": raw.tolist(),
                              "confidence": np.round(conf, 4).tolist(),
                              "label_probs": word_probs[i],
                              "block_probs": {int(b): v[1] for b, v in block_out[i].items()}})
        t3 = time.time()
        timings.update(prepare_ms=round((t1 - t0) * 1000, 1), model_ms=round((t2 - t1) * 1000, 1),
                       post_ms=round((t3 - t2) * 1000, 1))
        return {"pages": out_pages, "timings": timings}


class RemoteLayoutEngine:
    """Same interface as LayoutEngine, but the model runs on another PaperGuard server (e.g. a cloud GPU)."""

    def __init__(self, url: str, timeout: float = 120.0):
        self.url = url.rstrip("/")
        self.timeout = timeout

    @property
    def info(self) -> dict:
        return {"backend": "remote", "url": self.url}

    def predict(self, pages: list[dict], n_pages: int | None = None) -> dict:
        import base64

        import httpx

        payload = {"n_pages": n_pages, "pages": [
            {**{k: v for k, v in p.items() if k != "image"},
             "image_b64": base64.b64encode(np.ascontiguousarray(p["image"]).tobytes()).decode()} for p in pages]}
        r = httpx.post(f"{self.url}/v1/layout", json=payload, timeout=self.timeout)
        r.raise_for_status()
        res = r.json()
        for p in res["pages"]:
            p["label_probs"] = np.asarray(p["label_probs"], dtype=np.float32)
            p["block_probs"] = {int(k): np.asarray(v) for k, v in p["block_probs"].items()}
        return res


def decode_remote_pages(pages: list[dict]) -> list[dict]:
    """Server side of RemoteLayoutEngine: rebuild page records from the JSON payload."""
    import base64

    out = []
    for p in pages:
        q = dict(p)
        q["image"] = np.frombuffer(base64.b64decode(q.pop("image_b64")), np.uint8).reshape(224, 224, 3)
        out.append(q)
    return out
