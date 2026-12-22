"""Local dense embedding backends: sentence-transformers (neural) and deterministic hash (offline CI)."""

from __future__ import annotations

import hashlib
import logging
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray

from app.retrieval.bm25 import tokenize_technical

logger = logging.getLogger(__name__)

FloatArray = NDArray[np.float32]


class BaseEmbedder(Protocol):
    """Protocol for dense L2-normalized embedding providers."""

    model_name: str
    dimension: int

    def embed_passages(self, texts: list[str]) -> FloatArray: ...
    def embed_query(self, query: str) -> FloatArray: ...


class HashEmbedder:
    """Deterministic local feature-hashing embedder for zero-download offline tests and CI."""

    def __init__(self, dimension: int = 384) -> None:
        self.model_name = "deterministic-hash-384"
        self.dimension = dimension

    def _encode_one(self, text: str) -> FloatArray:
        vec = np.zeros(self.dimension, dtype=np.float32)
        tokens = tokenize_technical(text)
        # Word unigrams + bigrams + character 4-grams for semantic-adjacent lexical matching
        features: list[tuple[str, float]] = []
        for tok in tokens:
            features.append((f"w:{tok}", 1.5))
            if len(tok) >= 4:
                for i in range(len(tok) - 3):
                    features.append((f"c:{tok[i : i + 4]}", 0.35))
        for i in range(len(tokens) - 1):
            features.append((f"b:{tokens[i]}_{tokens[i + 1]}", 1.2))

        for feat, weight in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            bucket = int.from_bytes(digest[:4], "little") % self.dimension
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[bucket] += sign * weight

        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec /= norm
        return vec

    def embed_passages(self, texts: list[str]) -> FloatArray:
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        return np.vstack([self._encode_one(t) for t in texts]).astype(np.float32)

    def embed_query(self, query: str) -> FloatArray:
        return self._encode_one(query)


class SentenceTransformerEmbedder:
    """Local neural embedding model via sentence-transformers (CUDA if available, else CPU)."""

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5") -> None:
        import torch
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(
            "Loading dense embedding model",
            extra={"structured_data": {"model": model_name, "device": device}},
        )
        self._model: Any = SentenceTransformer(model_name, device=device)
        dim = self._model.get_sentence_embedding_dimension()
        self.dimension = int(dim) if dim is not None else 384
        self._is_bge = "bge" in model_name.lower()

    def embed_passages(self, texts: list[str]) -> FloatArray:
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        embs = self._model.encode(
            texts,
            batch_size=32,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        return np.asarray(embs, dtype=np.float32)

    def embed_query(self, query: str) -> FloatArray:
        prefixed = (
            f"Represent this sentence for searching relevant passages: {query}"
            if self._is_bge
            else query
        )
        emb = self._model.encode(
            [prefixed],
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )[0]
        return np.asarray(emb, dtype=np.float32)


def create_embedder(backend: str, model_name: str) -> BaseEmbedder:
    """Factory returning the configured dense embedder backend."""
    if backend == "hash":
        return HashEmbedder()
    if backend == "sentence_transformers":
        return SentenceTransformerEmbedder(model_name=model_name)
    raise ValueError(f"Unsupported embedder backend: {backend}")
