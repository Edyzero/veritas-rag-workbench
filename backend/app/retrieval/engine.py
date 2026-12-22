"""Unified Hybrid Retrieval Engine supporting BM25, Dense, RRF, and Cross-Encoder Rerank."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import Document, DocumentChunk
from app.retrieval.bm25 import BM25Index
from app.retrieval.dense import DenseCosineIndex
from app.retrieval.embedder import BaseEmbedder, create_embedder
from app.retrieval.reranker import BaseReranker, create_reranker
from app.retrieval.rrf import FusedCandidate, reciprocal_rank_fusion

VALID_RETRIEVAL_MODES = ("bm25", "dense", "hybrid_rrf", "hybrid_rerank")


@dataclass(frozen=True)
class IndexedChunkRecord:
    chunk_id: str
    document_id: str
    doc_code: str
    doc_title: str
    doc_status: str
    effective_date: str
    strategy: str
    section_heading: str
    page_number: int
    char_start: int
    char_end: int
    token_count: int
    text: str
    parent_chunk_id: str | None
    parent_text: str | None
    has_injection_pattern: bool
    indexable_text: str

    @property
    def context_text(self) -> str:
        """Return expanded parent section text for parent_child chunks, else chunk text."""
        if self.strategy == "parent_child" and self.parent_text:
            return self.parent_text
        return self.text


@dataclass
class RetrievalCandidateTrace:
    record: IndexedChunkRecord
    bm25_rank: int | None
    bm25_score: float
    dense_rank: int | None
    dense_score: float
    rrf_rank: int | None
    rrf_score: float
    rerank_rank: int | None
    rerank_score: float | None
    rerank_delta: int | None
    selected_for_context: bool


@dataclass
class RetrievalResult:
    candidates: list[RetrievalCandidateTrace]
    selected: list[RetrievalCandidateTrace]
    embed_ms: float
    bm25_ms: float
    dense_ms: float
    rrf_ms: float
    rerank_ms: float
    top_score: float
    used_neural_reranker: bool


class _StrategyIndexBundle:
    def __init__(
        self,
        records: list[IndexedChunkRecord],
        bm25: BM25Index,
        dense: DenseCosineIndex,
        chunk_count_signature: tuple[int, str],
    ) -> None:
        self.records = records
        self.bm25 = bm25
        self.dense = dense
        self.signature = chunk_count_signature


class HybridRetrievalEngine:
    """Manages per-strategy BM25 + Dense vector indices and Cross-Encoder reranking."""

    def __init__(
        self,
        settings: Settings,
        embedder: BaseEmbedder | None = None,
        reranker: BaseReranker | None = None,
    ) -> None:
        self.settings = settings
        self._embedder = embedder
        self._reranker = reranker
        self._bundles: dict[str, _StrategyIndexBundle] = {}
        self._lock = threading.Lock()

    @property
    def embedder(self) -> BaseEmbedder:
        if self._embedder is None:
            self._embedder = create_embedder(
                backend=self.settings.embedder_backend,
                model_name=self.settings.embedding_model_name,
            )
        return self._embedder

    @property
    def reranker(self) -> BaseReranker:
        if self._reranker is None:
            self._reranker = create_reranker(
                backend=self.settings.reranker_backend,
                model_name=self.settings.reranker_model_name,
            )
        return self._reranker

    def invalidate(self, strategy: str | None = None) -> None:
        with self._lock:
            if strategy is None:
                self._bundles.clear()
            else:
                self._bundles.pop(strategy, None)

    def _build_indexable_text(self, doc: Document, chunk: DocumentChunk) -> str:
        status_banner = f"Status: {doc.status}"
        if doc.effective_date:
            status_banner += f" (Effective: {doc.effective_date})"
        return (
            f"[{doc.doc_code} | {doc.title} | {status_banner} | Section: {chunk.section_heading}]\n"
            f"{chunk.text}"
        )

    def _ensure_bundle(self, db: Session, strategy: str) -> _StrategyIndexBundle:
        rows = db.execute(
            select(DocumentChunk, Document)
            .join(Document, DocumentChunk.document_id == Document.id)
            .where(DocumentChunk.strategy == strategy)
            .order_by(Document.doc_code, DocumentChunk.chunk_index)
        ).all()

        sig_tail = rows[-1][0].id if rows else ""
        signature = (len(rows), sig_tail)

        with self._lock:
            existing = self._bundles.get(strategy)
            if existing is not None and existing.signature == signature:
                return existing

        records: list[IndexedChunkRecord] = []
        index_texts: list[str] = []
        for chunk, doc in rows:
            idx_text = self._build_indexable_text(doc, chunk)
            records.append(
                IndexedChunkRecord(
                    chunk_id=chunk.id,
                    document_id=doc.id,
                    doc_code=doc.doc_code,
                    doc_title=doc.title,
                    doc_status=doc.status,
                    effective_date=doc.effective_date,
                    strategy=chunk.strategy,
                    section_heading=chunk.section_heading,
                    page_number=chunk.page_number,
                    char_start=chunk.char_start,
                    char_end=chunk.char_end,
                    token_count=chunk.token_count,
                    text=chunk.text,
                    parent_chunk_id=chunk.parent_chunk_id,
                    parent_text=chunk.parent_text,
                    has_injection_pattern=chunk.has_injection_pattern,
                    indexable_text=idx_text,
                )
            )
            index_texts.append(idx_text)

        bm25 = BM25Index(index_texts)
        embeddings = self.embedder.embed_passages(index_texts)
        dense = DenseCosineIndex(embeddings)
        bundle = _StrategyIndexBundle(
            records=records,
            bm25=bm25,
            dense=dense,
            chunk_count_signature=signature,
        )
        with self._lock:
            self._bundles[strategy] = bundle
        return bundle

    def retrieve(
        self,
        db: Session,
        query: str,
        strategy: str = "structural",
        mode: str = "hybrid_rerank",
        top_k_candidates: int | None = None,
        top_n: int | None = None,
        rrf_k: int | None = None,
        bm25_weight: float | None = None,
        dense_weight: float | None = None,
    ) -> RetrievalResult:
        """Execute Stage 2 (BM25 + Dense + RRF) and Stage 3 (Cross-Encoder Rerank)."""
        if mode not in VALID_RETRIEVAL_MODES:
            raise ValueError(f"Invalid retrieval mode '{mode}'. Expected one of {VALID_RETRIEVAL_MODES}.")

        bundle = self._ensure_bundle(db, strategy)
        if not bundle.records:
            return RetrievalResult(
                candidates=[],
                selected=[],
                embed_ms=0.0,
                bm25_ms=0.0,
                dense_ms=0.0,
                rrf_ms=0.0,
                rerank_ms=0.0,
                top_score=0.0,
                used_neural_reranker=False,
            )

        k_cand = top_k_candidates or self.settings.retrieval_top_k_candidates
        n_select = top_n or self.settings.retrieval_top_n_rerank
        k_rrf = rrf_k or self.settings.rrf_k
        w_bm25 = self.settings.rrf_bm25_weight if bm25_weight is None else bm25_weight
        w_dense = self.settings.rrf_dense_weight if dense_weight is None else dense_weight

        # Stage 2a: BM25 always computed when mode needs it or for full debugger telemetry
        t0 = time.perf_counter()
        bm25_raw = bundle.bm25.search(query, top_k=max(k_cand * 2, 40))
        bm25_ms = (time.perf_counter() - t0) * 1000.0

        # Stage 2b: Query embedding + Dense cosine similarity
        t1 = time.perf_counter()
        q_vec = self.embedder.embed_query(query)
        embed_ms = (time.perf_counter() - t1) * 1000.0

        t2 = time.perf_counter()
        dense_raw = bundle.dense.search(q_vec, top_k=max(k_cand * 2, 40))
        dense_ms = (time.perf_counter() - t2) * 1000.0

        # Stage 2c: RRF Fusion
        t3 = time.perf_counter()
        fused_all = reciprocal_rank_fusion(
            bm25_results=bm25_raw,
            dense_results=dense_raw,
            k=k_rrf,
            bm25_weight=w_bm25,
            dense_weight=w_dense,
            top_k=max(k_cand, n_select),
        )
        rrf_ms = (time.perf_counter() - t3) * 1000.0

        bm25_lookup = {idx: (rank, score) for rank, (idx, score) in enumerate(bm25_raw, start=1)}
        dense_lookup = {idx: (rank, score) for rank, (idx, score) in enumerate(dense_raw, start=1)}
        rrf_lookup = {c.item_idx: c for c in fused_all}

        # Determine ordering per requested retrieval mode
        rerank_ms = 0.0
        used_neural = False
        traces: list[RetrievalCandidateTrace] = []

        if mode == "bm25":
            ordered_indices = [idx for idx, _ in bm25_raw[:k_cand]]
            for idx in ordered_indices:
                b_rank, b_score = bm25_lookup.get(idx, (None, 0.0))
                d_rank, d_score = dense_lookup.get(idx, (None, 0.0))
                f_cand: FusedCandidate | None = rrf_lookup.get(idx)
                traces.append(
                    RetrievalCandidateTrace(
                        record=bundle.records[idx],
                        bm25_rank=b_rank,
                        bm25_score=b_score,
                        dense_rank=d_rank,
                        dense_score=d_score,
                        rrf_rank=f_cand.rrf_rank if f_cand else None,
                        rrf_score=f_cand.rrf_score if f_cand else 0.0,
                        rerank_rank=None,
                        rerank_score=None,
                        rerank_delta=None,
                        selected_for_context=False,
                    )
                )
            top_score = traces[0].bm25_score if traces else 0.0

        elif mode == "dense":
            ordered_indices = [idx for idx, _ in dense_raw[:k_cand]]
            for idx in ordered_indices:
                b_rank, b_score = bm25_lookup.get(idx, (None, 0.0))
                d_rank, d_score = dense_lookup.get(idx, (None, 0.0))
                f_cand = rrf_lookup.get(idx)
                traces.append(
                    RetrievalCandidateTrace(
                        record=bundle.records[idx],
                        bm25_rank=b_rank,
                        bm25_score=b_score,
                        dense_rank=d_rank,
                        dense_score=d_score,
                        rrf_rank=f_cand.rrf_rank if f_cand else None,
                        rrf_score=f_cand.rrf_score if f_cand else 0.0,
                        rerank_rank=None,
                        rerank_score=None,
                        rerank_delta=None,
                        selected_for_context=False,
                    )
                )
            top_score = traces[0].dense_score if traces else 0.0

        elif mode == "hybrid_rrf":
            for f_cand in fused_all[:k_cand]:
                traces.append(
                    RetrievalCandidateTrace(
                        record=bundle.records[f_cand.item_idx],
                        bm25_rank=f_cand.bm25_rank,
                        bm25_score=f_cand.bm25_score,
                        dense_rank=f_cand.dense_rank,
                        dense_score=f_cand.dense_score,
                        rrf_rank=f_cand.rrf_rank,
                        rrf_score=f_cand.rrf_score,
                        rerank_rank=None,
                        rerank_score=None,
                        rerank_delta=None,
                        selected_for_context=False,
                    )
                )
            top_score = traces[0].rrf_score if traces else 0.0

        else:  # hybrid_rerank
            pool = fused_all[:k_cand]
            passages = [bundle.records[c.item_idx].indexable_text for c in pool]
            t4 = time.perf_counter()
            scores = self.reranker.score_pairs(query, passages)
            rerank_ms = (time.perf_counter() - t4) * 1000.0
            used_neural = self.reranker.is_neural

            scored_pool = sorted(
                zip(pool, scores, strict=True),
                key=lambda pair: (-pair[1], pair[0].rrf_rank or 999),
            )
            for new_rank, (f_cand, r_score) in enumerate(scored_pool, start=1):
                delta = (f_cand.rrf_rank - new_rank) if f_cand.rrf_rank is not None else None
                traces.append(
                    RetrievalCandidateTrace(
                        record=bundle.records[f_cand.item_idx],
                        bm25_rank=f_cand.bm25_rank,
                        bm25_score=f_cand.bm25_score,
                        dense_rank=f_cand.dense_rank,
                        dense_score=f_cand.dense_score,
                        rrf_rank=f_cand.rrf_rank,
                        rrf_score=f_cand.rrf_score,
                        rerank_rank=new_rank,
                        rerank_score=round(float(r_score), 6),
                        rerank_delta=delta,
                        selected_for_context=False,
                    )
                )
            top_score = float(traces[0].rerank_score) if traces and traces[0].rerank_score is not None else 0.0

        selected = traces[:n_select]
        for s in selected:
            s.selected_for_context = True

        return RetrievalResult(
            candidates=traces,
            selected=selected,
            embed_ms=round(embed_ms, 2),
            bm25_ms=round(bm25_ms, 2),
            dense_ms=round(dense_ms, 2),
            rrf_ms=round(rrf_ms, 2),
            rerank_ms=round(rerank_ms, 2),
            top_score=round(top_score, 6),
            used_neural_reranker=used_neural,
        )
