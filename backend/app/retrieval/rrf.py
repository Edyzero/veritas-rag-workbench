"""Reciprocal Rank Fusion (RRF) combining sparse BM25 and dense vector rankings."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class FusedCandidate:
    item_idx: int
    bm25_rank: int | None = None
    bm25_score: float = 0.0
    dense_rank: int | None = None
    dense_score: float = 0.0
    rrf_rank: int | None = None
    rrf_score: float = 0.0


def reciprocal_rank_fusion(
    bm25_results: list[tuple[int, float]],
    dense_results: list[tuple[int, float]],
    k: int = 60,
    bm25_weight: float = 1.0,
    dense_weight: float = 1.0,
    top_k: int = 20,
) -> list[FusedCandidate]:
    """Combine sparse and dense ranked lists using weighted Reciprocal Rank Fusion.

    RRF(d) = w_bm25 / (k + rank_bm25(d)) + w_dense / (k + rank_dense(d))
    Ranks are 1-indexed. Full per-stage ranks and raw scores are preserved.
    """
    candidates: dict[int, FusedCandidate] = {}

    for rank, (item_idx, score) in enumerate(bm25_results, start=1):
        cand = candidates.setdefault(item_idx, FusedCandidate(item_idx=item_idx))
        cand.bm25_rank = rank
        cand.bm25_score = score
        cand.rrf_score += bm25_weight / (k + rank)

    for rank, (item_idx, score) in enumerate(dense_results, start=1):
        cand = candidates.setdefault(item_idx, FusedCandidate(item_idx=item_idx))
        cand.dense_rank = rank
        cand.dense_score = score
        cand.rrf_score += dense_weight / (k + rank)

    ordered = sorted(
        candidates.values(),
        key=lambda c: (-c.rrf_score, -(c.dense_score + c.bm25_score), c.item_idx),
    )[:top_k]

    for rrf_rank, cand in enumerate(ordered, start=1):
        cand.rrf_rank = rrf_rank

    return ordered
