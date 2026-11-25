"""Normalized BGE embeddings on the configured device, with serialized inference."""
from __future__ import annotations

import threading

import numpy as np
import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer

DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"
_LOCK = threading.Lock()
_CACHE: dict[tuple[str, str], "Embedder"] = {}


class Embedder:
    def __init__(self, model_name: str = DEFAULT_MODEL, device: str = "cpu"):
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model_name = model_name
        self.device = device
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModel.from_pretrained(model_name)
        self.model.to(device)
        self.model.eval()
        self.dim = int(self.model.config.hidden_size)
        self._inference_lock = threading.Lock()

    def encode(self, texts: list[str], batch_size: int = 32, max_length: int = 512) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        vecs = []
        use_bf16 = self.device == "cpu" and bool(
            getattr(torch.cpu, "_is_avx512_bf16_supported", lambda: False)()
        )
        use_fp16 = self.device == "cuda"
        amp_dev = "cuda" if use_fp16 else "cpu"
        amp_dtype = torch.float16 if use_fp16 else torch.bfloat16
        with self._inference_lock, torch.inference_mode():
            for i in range(0, len(texts), batch_size):
                batch = texts[i:i + batch_size]
                enc = self.tokenizer(batch, padding=True, truncation=False, return_tensors="pt")
                if enc["input_ids"].shape[1] > max_length:
                    raise ValueError("Passage exceeds embedding context; rebuild with token-aware chunks.")
                enc = {k: v.to(self.device) for k, v in enc.items()}
                with torch.amp.autocast(amp_dev, dtype=amp_dtype, enabled=use_fp16 or use_bf16):
                    out = self.model(**enc)
                cls = F.normalize(out.last_hidden_state[:, 0].float(), p=2, dim=-1)
                vecs.append(cls.cpu().numpy().astype(np.float32))
        return np.vstack(vecs)


def get_embedder(model_name: str = DEFAULT_MODEL, device: str = "cpu") -> Embedder:
    key = (model_name, device)
    with _LOCK:
        emb = _CACHE.get(key)
        if emb is None:
            emb = Embedder(model_name, device)
            _CACHE[key] = emb
        return emb
