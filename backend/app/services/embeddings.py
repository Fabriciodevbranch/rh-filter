"""Multilingual lightweight CPU ONNX embeddings (fastembed) with deterministic fallback."""

from __future__ import annotations

import hashlib
import logging
import math
import re
from threading import Lock
from typing import Sequence

from app.config import settings

logger = logging.getLogger(__name__)

_FALLBACK_DIM = 384


class EmbeddingService:
    """Lazy-loaded multilingual CPU ONNX embedding model (~120MB) with clean offline fallback."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._model = None
        self._initialized = False
        self._backend_name = "uninitialized"

    @property
    def backend_name(self) -> str:
        if not self._initialized:
            self._init_model()
        return self._backend_name

    @property
    def status_name(self) -> str:
        if not self._initialized:
            if settings.enable_onnx_embeddings:
                return f"onnx:{settings.embedding_model} (lazy-ready)"
            return "local-hash-384"
        return self._backend_name

    def _init_model(self) -> None:
        with self._lock:
            if self._initialized:
                return
            self._initialized = True
            if not settings.enable_onnx_embeddings:
                self._backend_name = "local-hash-384"
                return
            try:
                from fastembed import TextEmbedding

                settings.ensure_dirs()
                self._model = TextEmbedding(
                    model_name=settings.embedding_model,
                    cache_dir=settings.model_cache_dir,
                )
                self._backend_name = f"onnx:{settings.embedding_model}"
                logger.info("Loaded ONNX embedding model: %s", settings.embedding_model)
            except Exception as exc:
                logger.warning("ONNX embedding unavailable (%s); falling back to local-hash-384.", exc)
                self._model = None
                self._backend_name = "local-hash-384"

    def _prepare_text(self, text: str, kind: str) -> str:
        snippet = (text or "").strip()[:4000]
        if "e5" in settings.embedding_model.lower():
            prefix = "query: " if kind == "query" else "passage: "
            return prefix + snippet
        return snippet

    def embed_one(self, text: str, kind: str = "passage") -> list[float]:
        return self.embed_many([text], kind=kind)[0]

    def embed_many(self, texts: Sequence[str], kind: str = "passage") -> list[list[float]]:
        if not texts:
            return []
        self._init_model()
        if self._model is not None:
            prepared = [self._prepare_text(t, kind) for t in texts]
            vectors = list(self._model.embed(prepared))
            return [[round(float(x), 6) for x in vec] for vec in vectors]
        return [_hash_embed(t) for t in texts]


def _hash_embed(text: str, dim: int = _FALLBACK_DIM) -> list[float]:
    """Deterministic multilingual character+word n-gram projection fallback (zero external deps)."""
    vec = [0.0] * dim
    cleaned = re.sub(r"\s+", " ", (text or "").lower()).strip()
    if not cleaned:
        return vec
    words = re.findall(r"[a-z0-9+#à-ÿ]{2,}", cleaned)
    features: list[str] = list(words)
    # Add word bigrams + character 4-grams for cross-lingual/morphological resilience
    features.extend(f"{words[i]}_{words[i+1]}" for i in range(len(words) - 1))
    for w in words[:250]:
        if len(w) >= 4:
            for i in range(len(w) - 3):
                features.append(f"c:{w[i:i+4]}")

    for feat in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def cosine_similarity(a: Sequence[float] | None, b: Sequence[float] | None) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(-1.0, min(1.0, dot / (norm_a * norm_b)))


def average_vectors(vectors: Sequence[Sequence[float]]) -> list[float]:
    valid = [v for v in vectors if v]
    if not valid:
        return []
    dim = len(valid[0])
    valid = [v for v in valid if len(v) == dim]
    if not valid:
        return []
    avg = [sum(v[i] for v in valid) / len(valid) for i in range(dim)]
    norm = math.sqrt(sum(x * x for x in avg))
    if norm > 0:
        avg = [x / norm for x in avg]
    return avg


embedding_service = EmbeddingService()
