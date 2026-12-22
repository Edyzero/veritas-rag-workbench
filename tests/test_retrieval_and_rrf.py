"""Tests for BM25, dense cosine similarity, RRF fusion math, and reranker ordering."""

from __future__ import annotations

import math

import numpy as np
from app.retrieval.bm25 import BM25Index, tokenize_technical
from app.retrieval.dense import DenseCosineIndex
from app.retrieval.embedder import HashEmbedder
from app.retrieval.reranker import LexicalOverlapReranker
from app.retrieval.rrf import reciprocal_rank_fusion


def test_bm25_technical_tokenization_and_ranking() -> None:
    tokens = tokenize_technical("POL-001-v2 allows 12,000 req/min on port 6432")
    assert "pol-001-v2" in tokens
    assert "12000" in tokens
    assert "6432" in tokens

    corpus = [
        "ADR-001 standardizes Apache Kafka KRaft mode with 5 controllers.",
        "SPEC-001 Enterprise plan allows 12,000 req/min sustained rate limit.",
        "SEC-007 ransomware containment zero-ransom clean-room recovery.",
    ]
    idx = BM25Index(corpus)
    results = idx.search("Enterprise 12,000 req/min rate limit", top_k=3)
    assert results[0][0] == 1
    assert results[0][1] > 0.0


def test_dense_cosine_similarity_is_l2_normalized() -> None:
    embedder = HashEmbedder(dimension=384)
    passages = [
        "PgBouncer listens on TCP port 6432 using TLS 1.3.",
        "Argo Rollouts shifts canary traffic from 5% to 25% to 50%.",
    ]
    vecs = embedder.embed_passages(passages)
    norms = np.linalg.norm(vecs, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-5)

    dense = DenseCosineIndex(vecs)
    q = embedder.embed_query("Which port does PgBouncer use?")
    ranked = dense.search(q, top_k=2)
    assert ranked[0][0] == 0
    assert -1.0 <= ranked[0][1] <= 1.0


def test_rrf_formula_exact_scores_and_consensus_boost() -> None:
    # Doc 2 is rank 2 in both BM25 and Dense -> 1/62 + 1/62 = 0.032258
    # Doc 0 is rank 1 in BM25 only -> 1/61 = 0.016393
    # Doc 1 is rank 1 in Dense only -> 1/61 = 0.016393
    bm25 = [(0, 10.0), (2, 8.0), (3, 4.0)]
    dense = [(1, 0.92), (2, 0.88), (4, 0.70)]

    fused = reciprocal_rank_fusion(bm25, dense, k=60, bm25_weight=1.0, dense_weight=1.0, top_k=5)
    assert fused[0].item_idx == 2
    assert fused[0].bm25_rank == 2
    assert fused[0].dense_rank == 2
    assert fused[0].rrf_rank == 1
    assert math.isclose(fused[0].rrf_score, (1.0 / 62.0) + (1.0 / 62.0), rel_tol=1e-6)

    # Custom weights favor dense
    fused_dense_heavy = reciprocal_rank_fusion(bm25, dense, k=60, bm25_weight=0.5, dense_weight=2.0, top_k=5)
    assert fused_dense_heavy[0].item_idx == 2
    assert fused_dense_heavy[1].item_idx == 1


def test_reranker_promotes_active_policy_over_superseded() -> None:
    reranker = LexicalOverlapReranker()
    passages = [
        "[POL-001-v1 | Status: SUPERSEDED] Application debug logs retained for 90 days.",
        "[POL-001-v2 | Status: ACTIVE] Application debug logs retained for 30 days under active policy.",
    ]
    scores = reranker.score_pairs(
        "Under the active data retention policy how long are debug logs retained?",
        passages,
    )
    assert scores[1] > scores[0]
