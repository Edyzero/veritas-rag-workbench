"""Dense cosine similarity index over L2-normalized embedding matrices."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float32]


def l2_normalize(vectors: FloatArray) -> FloatArray:
    """L2-normalize rows of a 2D array (or a single 1D vector)."""
    if vectors.ndim == 1:
        norm = float(np.linalg.norm(vectors))
        return (vectors / norm).astype(np.float32) if norm > 0.0 else vectors.astype(np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    safe_norms = np.where(norms > 0.0, norms, 1.0)
    return (vectors / safe_norms).astype(np.float32)


class DenseCosineIndex:
    """Exact cosine similarity search over L2-normalized float32 embeddings."""

    def __init__(self, embeddings: FloatArray) -> None:
        if embeddings.size == 0:
            self._matrix = np.zeros((0, 0), dtype=np.float32)
        else:
            self._matrix = l2_normalize(embeddings)

    @property
    def size(self) -> int:
        return int(self._matrix.shape[0])

    def search(self, query_embedding: FloatArray, top_k: int) -> list[tuple[int, float]]:
        if self._matrix.shape[0] == 0:
            return []
        q = l2_normalize(query_embedding)
        scores = self._matrix @ q
        k = min(top_k, int(scores.shape[0]))
        if k <= 0:
            return []
        top_indices = np.argsort(-scores)[:k]
        return [(int(idx), float(scores[idx])) for idx in top_indices]
