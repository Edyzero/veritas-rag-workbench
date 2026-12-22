"""Local Cross-Encoder reranker (ms-marco-MiniLM-L-6-v2) and deterministic lexical fallback."""

from __future__ import annotations

import logging
import re
from typing import Any, Protocol

from app.retrieval.bm25 import tokenize_technical

logger = logging.getLogger(__name__)

ACTIVE_QUERY_HINT_RE = re.compile(
    r"\b(?:active|current|currently|latest|now|supersede|effective|v2)\b", re.IGNORECASE
)


class BaseReranker(Protocol):
    """Protocol for passage reranking backends."""

    model_name: str
    is_neural: bool

    def score_pairs(self, query: str, passages: list[str]) -> list[float]: ...


class CrossEncoderReranker:
    """Local HuggingFace Cross-Encoder reranker running on CUDA or CPU."""

    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2") -> None:
        import torch
        from sentence_transformers import CrossEncoder

        self.model_name = model_name
        self.is_neural = True
        device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(
            "Loading Cross-Encoder reranker",
            extra={"structured_data": {"model": model_name, "device": device}},
        )
        self._model: Any = CrossEncoder(model_name, device=device)

    def score_pairs(self, query: str, passages: list[str]) -> list[float]:
        if not passages:
            return []
        pairs = [(query, p) for p in passages]
        scores = self._model.predict(pairs, show_progress_bar=False)
        return [float(s) for s in scores]


class LexicalOverlapReranker:
    """Deterministic lexical + bigram + status-aware reranker for offline tests and CI."""

    def __init__(self) -> None:
        self.model_name = "deterministic-lexical-reranker"
        self.is_neural = False

    def score_pairs(self, query: str, passages: list[str]) -> list[float]:
        stop = {
            "the", "a", "an", "is", "are", "was", "were", "for", "of", "in", "to",
            "and", "or", "what", "which", "how", "does", "do", "can", "under", "on",
            "at", "by", "from", "with", "that", "this", "be", "must", "should",
        }
        q_tokens = [t for t in tokenize_technical(query) if t not in stop and len(t) > 1]
        q_set = set(q_tokens)
        q_bigrams = {(q_tokens[i], q_tokens[i + 1]) for i in range(len(q_tokens) - 1)}
        prefers_active = bool(ACTIVE_QUERY_HINT_RE.search(query))

        scores: list[float] = []
        for passage in passages:
            p_tokens = tokenize_technical(passage)
            p_set = set(p_tokens)
            if not q_set or not p_set:
                scores.append(0.0)
                continue
            unigram_cov = len(q_set & p_set) / len(q_set)
            p_bigrams = {(p_tokens[i], p_tokens[i + 1]) for i in range(len(p_tokens) - 1)}
            bigram_cov = (len(q_bigrams & p_bigrams) / len(q_bigrams)) if q_bigrams else 0.0
            score = 0.72 * unigram_cov + 0.28 * bigram_cov

            if prefers_active:
                upper_head = passage[:240].upper()
                if "STATUS: ACTIVE" in upper_head:
                    score += 0.08
                elif "STATUS: SUPERSEDED" in upper_head:
                    score -= 0.12

            scores.append(round(float(score), 6))
        return scores


def create_reranker(backend: str, model_name: str) -> BaseReranker:
    """Factory returning the configured reranker backend."""
    if backend == "lexical":
        return LexicalOverlapReranker()
    if backend == "cross_encoder":
        return CrossEncoderReranker(model_name=model_name)
    raise ValueError(f"Unsupported reranker backend: {backend}")
