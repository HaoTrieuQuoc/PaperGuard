"""Local semantic similarity verifier. No API calls; scores are not probabilities."""
from __future__ import annotations

import threading
from functools import lru_cache

DEFAULT_RERANKER = "cross-encoder/stsb-roberta-base"


class SemanticVerifier:
    def __init__(self, model_name: str = DEFAULT_RERANKER, device: str = "cpu"):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model_name = model_name
        self.device = device
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name).to(device).eval()
        if self.model.config.num_labels != 1:
            raise ValueError("Memory requires a single-output STS cross-encoder.")
        self._torch = torch
        self._lock = threading.Lock()

    def predict(self, pairs: list[tuple[str, str]], batch_size: int = 16) -> list[float]:
        scores = []
        with self._lock, self._torch.inference_mode():
            for start in range(0, len(pairs), batch_size):
                batch = pairs[start:start + batch_size]
                enc = self.tokenizer([p[0] for p in batch], [p[1] for p in batch],
                                     padding=True, truncation=False, return_tensors="pt")
                if enc["input_ids"].shape[1] > 512:
                    raise ValueError("Passage exceeds verifier context. Rebuild the corpus with the v2 chunker.")
                logits = self.model(**{k: v.to(self.device) for k, v in enc.items()}).logits
                scores.extend(self._torch.sigmoid(logits.flatten()).cpu().tolist())
        return scores


_LOAD_LOCK = threading.Lock()


@lru_cache(maxsize=2)
def _load(model_name: str, device: str) -> SemanticVerifier:
    return SemanticVerifier(model_name, device)


def get_verifier(model_name: str = DEFAULT_RERANKER, device: str = "cpu") -> SemanticVerifier:
    with _LOAD_LOCK:
        return _load(model_name, device)
