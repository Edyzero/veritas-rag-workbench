"""Sparse lexical BM25 retrieval using rank-bm25 with technical identifier tokenization."""

from __future__ import annotations

import re

from rank_bm25 import BM25Okapi

WORD_RE = re.compile(r"[a-z0-9]+(?:[-_.][a-z0-9]+)*", re.IGNORECASE)
SUB_SPLIT_RE = re.compile(r"[-_.]")


def tokenize_technical(text: str) -> list[str]:
    """Tokenize technical docs preserving compound IDs (e.g. ADR-001, POL-001-v2) and sub-tokens."""
    normalized = re.sub(r"(\d),(\d{3})", r"\1\2", text.lower())
    raw_tokens = WORD_RE.findall(normalized)
    tokens: list[str] = []
    for tok in raw_tokens:
        tokens.append(tok)
        if "-" in tok or "_" in tok or "." in tok:
            parts = [p for p in SUB_SPLIT_RE.split(tok) if p]
            if len(parts) > 1:
                tokens.extend(parts)
    return tokens


class BM25Index:
    """Wrapper over BM25Okapi returning ranked (doc_index, score) pairs."""

    def __init__(self, texts: list[str]) -> None:
        self._size = len(texts)
        tokenized = [tokenize_technical(t) for t in texts]
        self._bm25 = BM25Okapi(tokenized) if tokenized else None

    def search(self, query: str, top_k: int) -> list[tuple[int, float]]:
        if self._bm25 is None or self._size == 0:
            return []
        q_tokens = tokenize_technical(query)
        if not q_tokens:
            return []
        scores = self._bm25.get_scores(q_tokens)
        ranked = sorted(
            ((idx, float(score)) for idx, score in enumerate(scores) if float(score) > 0.0),
            key=lambda pair: (-pair[1], pair[0]),
        )
        return ranked[:top_k]
