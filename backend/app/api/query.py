"""Query execution, retrieval pipeline debugger, and configuration comparison endpoints."""

from __future__ import annotations

from typing import Literal, cast

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.dependencies import AppContainer, get_container, get_db
from app.providers.base import CloudProviderDisabledError, ProviderError
from app.retrieval.engine import RetrievalCandidateTrace
from app.schemas.query import (
    CitationSourceResponse,
    CompareRequest,
    CompareResponse,
    CompareSideResult,
    LatencyBreakdown,
    QueryRequest,
    QueryResponse,
    RetrievalCandidateResponse,
    RetrievalDebugRequest,
    RetrievalDebugResponse,
    VerifiedClaimResponse,
)

router = APIRouter(prefix="/query", tags=["query"])


def _serialize_candidate(cand: RetrievalCandidateTrace) -> RetrievalCandidateResponse:
    rec = cand.record
    return RetrievalCandidateResponse(
        chunk_id=rec.chunk_id,
        document_id=rec.document_id,
        doc_code=rec.doc_code,
        doc_title=rec.doc_title,
        doc_status=rec.doc_status,
        effective_date=rec.effective_date,
        section_heading=rec.section_heading,
        page_number=rec.page_number,
        bm25_rank=cand.bm25_rank,
        bm25_score=round(cand.bm25_score, 5),
        dense_rank=cand.dense_rank,
        dense_score=round(cand.dense_score, 5),
        rrf_rank=cand.rrf_rank,
        rrf_score=round(cand.rrf_score, 6),
        rerank_rank=cand.rerank_rank,
        rerank_score=round(cand.rerank_score, 5) if cand.rerank_score is not None else None,
        rerank_delta=cand.rerank_delta,
        selected_for_context=cand.selected_for_context,
        has_injection_pattern=rec.has_injection_pattern,
        snippet=rec.text[:320],
    )


@router.post("", response_model=QueryResponse)
def execute_query(
    payload: QueryRequest,
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
) -> QueryResponse:
    try:
        result = container.orchestrator.run_query(
            db=db,
            question=payload.question,
            retrieval_mode=payload.retrieval_mode,
            chunking_strategy=payload.chunking_strategy,
            provider_name=payload.provider,
            model_override=payload.model,
            top_k=payload.top_k,
            top_n=payload.top_n,
            persist=True,
        )
    except CloudProviderDisabledError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return QueryResponse(
        query_id=result.query_id,
        question=result.question,
        retrieval_mode=result.retrieval_mode,
        chunking_strategy=result.chunking_strategy,
        provider=result.provider,
        model_name=result.model_name,
        answer=result.answer,
        abstained=result.abstained,
        abstention_reason=result.abstention_reason,
        low_evidence_warning=result.low_evidence_warning,
        groundedness_score=result.groundedness_score,
        citation_validity_rate=result.citation_validity_rate,
        supported_claims=result.verification.supported_count,
        partial_claims=result.verification.partial_count,
        unsupported_claims=result.verification.unsupported_count,
        injection_detected=result.injection_detected,
        injection_warnings=result.injection_warnings,
        citation_sources=[CitationSourceResponse(**s) for s in result.citation_sources],
        claims=[
            VerifiedClaimResponse(
                claim_index=c.claim_index,
                claim_text=c.claim_text,
                cited_chunk_ids=c.cited_chunk_ids,
                valid_cited_chunk_ids=c.valid_cited_chunk_ids,
                supporting_quote=c.supporting_quote,
                status=cast(Literal["SUPPORTED", "PARTIAL", "UNSUPPORTED"], c.status),
                support_score=c.support_score,
                quote_match_score=c.quote_match_score,
                lexical_overlap_score=c.lexical_overlap_score,
                numeric_consistency_score=c.numeric_consistency_score,
                nli_entailment_score=c.nli_entailment_score,
                explanation=c.explanation,
            )
            for c in result.verification.claims
        ],
        retrieval_candidates=[_serialize_candidate(c) for c in result.retrieval.candidates],
        latency_ms=LatencyBreakdown(**result.latency_ms),
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        total_tokens=result.total_tokens,
        raw_model_output=result.raw_model_output,
        created_at=result.created_at,
    )


@router.post("/debug", response_model=RetrievalDebugResponse)
def debug_retrieval(
    payload: RetrievalDebugRequest,
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
) -> RetrievalDebugResponse:
    res = container.retrieval_engine.retrieve(
        db=db,
        query=payload.question,
        strategy=payload.chunking_strategy,
        mode=payload.retrieval_mode,
        top_k_candidates=payload.top_k,
        top_n=payload.top_n,
    )
    return RetrievalDebugResponse(
        question=payload.question,
        retrieval_mode=payload.retrieval_mode,
        chunking_strategy=payload.chunking_strategy,
        top_score=res.top_score,
        used_neural_reranker=res.used_neural_reranker,
        embed_ms=res.embed_ms,
        bm25_ms=res.bm25_ms,
        dense_ms=res.dense_ms,
        rrf_ms=res.rrf_ms,
        rerank_ms=res.rerank_ms,
        candidates=[_serialize_candidate(c) for c in res.candidates],
    )


@router.post("/compare", response_model=CompareResponse)
def compare_retrieval_configs(
    payload: CompareRequest,
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
) -> CompareResponse:
    left_res = container.retrieval_engine.retrieve(
        db=db,
        query=payload.question,
        strategy=payload.left.chunking_strategy,
        mode=payload.left.retrieval_mode,
        top_n=payload.left.top_n,
    )
    right_res = container.retrieval_engine.retrieve(
        db=db,
        query=payload.question,
        strategy=payload.right.chunking_strategy,
        mode=payload.right.retrieval_mode,
        top_n=payload.right.top_n,
    )

    left_docs = [c.record.doc_code for c in left_res.selected]
    right_docs = [c.record.doc_code for c in right_res.selected]
    union = set(left_docs) | set(right_docs)
    overlap = len(set(left_docs) & set(right_docs)) / len(union) if union else 0.0

    return CompareResponse(
        question=payload.question,
        left=CompareSideResult(
            label=payload.left.label,
            retrieval_mode=payload.left.retrieval_mode,
            chunking_strategy=payload.left.chunking_strategy,
            top_score=left_res.top_score,
            total_retrieval_ms=round(
                left_res.embed_ms + left_res.bm25_ms + left_res.dense_ms + left_res.rrf_ms + left_res.rerank_ms,
                2,
            ),
            selected_doc_codes=left_docs,
            candidates=[_serialize_candidate(c) for c in left_res.candidates[:10]],
        ),
        right=CompareSideResult(
            label=payload.right.label,
            retrieval_mode=payload.right.retrieval_mode,
            chunking_strategy=payload.right.chunking_strategy,
            top_score=right_res.top_score,
            total_retrieval_ms=round(
                right_res.embed_ms + right_res.bm25_ms + right_res.dense_ms + right_res.rrf_ms + right_res.rerank_ms,
                2,
            ),
            selected_doc_codes=right_docs,
            candidates=[_serialize_candidate(c) for c in right_res.candidates[:10]],
        ),
        doc_overlap_ratio=round(overlap, 4),
    )
