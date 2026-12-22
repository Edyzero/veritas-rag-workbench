"""Query history, feedback recording, and formula-safe CSV/JSON audit log export endpoints."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse, Response
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.db.models import ClaimVerificationLog, QueryLog, RetrievalCandidateLog
from app.dependencies import get_db
from app.schemas.history import (
    FeedbackRequest,
    FeedbackResponse,
    HistoryListItem,
    HistoryListResponse,
)
from app.security.csv_safe import neutralize_csv_cell

router = APIRouter(prefix="/history", tags=["history"])


def _safe_total_ms(latency_json: str) -> float:
    try:
        data = json.loads(latency_json or "{}")
        return float(data.get("total_ms", 0.0))
    except Exception:
        return 0.0


@router.get("", response_model=HistoryListResponse)
def list_query_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = None,
    retrieval_mode: str | None = None,
    provider: str | None = None,
    abstained: bool | None = None,
    feedback: str | None = None,
    db: Session = Depends(get_db),
) -> HistoryListResponse:
    stmt = select(QueryLog)
    count_stmt = select(func.count(QueryLog.id))

    if retrieval_mode:
        stmt = stmt.where(QueryLog.retrieval_mode == retrieval_mode)
        count_stmt = count_stmt.where(QueryLog.retrieval_mode == retrieval_mode)
    if provider:
        stmt = stmt.where(QueryLog.provider == provider)
        count_stmt = count_stmt.where(QueryLog.provider == provider)
    if abstained is not None:
        stmt = stmt.where(QueryLog.abstained == abstained)
        count_stmt = count_stmt.where(QueryLog.abstained == abstained)
    if feedback:
        stmt = stmt.where(QueryLog.user_feedback == feedback)
        count_stmt = count_stmt.where(QueryLog.user_feedback == feedback)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(QueryLog.question.ilike(pattern) | QueryLog.answer.ilike(pattern))
        count_stmt = count_stmt.where(
            QueryLog.question.ilike(pattern) | QueryLog.answer.ilike(pattern)
        )

    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        stmt.order_by(desc(QueryLog.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [
        HistoryListItem(
            id=row.id,
            question=row.question,
            retrieval_mode=row.retrieval_mode,
            chunking_strategy=row.chunking_strategy,
            provider=row.provider,
            model_name=row.model_name,
            answer_preview=row.answer[:240],
            abstained=row.abstained,
            groundedness_score=row.groundedness_score,
            citation_validity_rate=row.citation_validity_rate,
            injection_detected=row.injection_detected,
            total_ms=_safe_total_ms(row.latency_json),
            total_tokens=row.total_tokens,
            user_feedback=row.user_feedback,
            feedback_comment=row.feedback_comment,
            created_at=row.created_at,
        )
        for row in rows
    ]
    return HistoryListResponse(total=total, page=page, page_size=page_size, items=items)


@router.get("/export")
def export_query_history(
    format: str = Query(default="csv", pattern="^(csv|json)$"),
    db: Session = Depends(get_db),
) -> Response:
    rows = db.scalars(select(QueryLog).order_by(desc(QueryLog.created_at)).limit(1000)).all()

    if format == "json":
        payload = [
            {
                "id": r.id,
                "created_at": r.created_at.isoformat(),
                "question": r.question,
                "retrieval_mode": r.retrieval_mode,
                "chunking_strategy": r.chunking_strategy,
                "provider": r.provider,
                "model_name": r.model_name,
                "answer": r.answer,
                "abstained": r.abstained,
                "abstention_reason": r.abstention_reason,
                "groundedness_score": r.groundedness_score,
                "citation_validity_rate": r.citation_validity_rate,
                "injection_detected": r.injection_detected,
                "latency_ms": json.loads(r.latency_json or "{}"),
                "total_tokens": r.total_tokens,
                "user_feedback": r.user_feedback,
                "feedback_comment": r.feedback_comment,
            }
            for r in rows
        ]
        return Response(
            content=json.dumps(payload, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="veritas-query-history.json"'},
        )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "created_at",
            "question",
            "retrieval_mode",
            "chunking_strategy",
            "provider",
            "model_name",
            "abstained",
            "groundedness_score",
            "citation_validity_rate",
            "injection_detected",
            "total_ms",
            "total_tokens",
            "user_feedback",
            "feedback_comment",
            "answer",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                neutralize_csv_cell(r.id),
                neutralize_csv_cell(r.created_at.isoformat()),
                neutralize_csv_cell(r.question),
                neutralize_csv_cell(r.retrieval_mode),
                neutralize_csv_cell(r.chunking_strategy),
                neutralize_csv_cell(r.provider),
                neutralize_csv_cell(r.model_name),
                neutralize_csv_cell(r.abstained),
                neutralize_csv_cell(r.groundedness_score),
                neutralize_csv_cell(r.citation_validity_rate),
                neutralize_csv_cell(r.injection_detected),
                neutralize_csv_cell(_safe_total_ms(r.latency_json)),
                neutralize_csv_cell(r.total_tokens),
                neutralize_csv_cell(r.user_feedback or ""),
                neutralize_csv_cell(r.feedback_comment or ""),
                neutralize_csv_cell(r.answer),
            ]
        )

    return PlainTextResponse(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="veritas-query-history.csv"'},
    )


@router.get("/{query_id}")
def get_query_detail(
    query_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    row = db.get(QueryLog, query_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Query log not found.")

    candidates = db.scalars(
        select(RetrievalCandidateLog)
        .where(RetrievalCandidateLog.query_id == query_id)
        .order_by(RetrievalCandidateLog.id.asc())
    ).all()
    claims = db.scalars(
        select(ClaimVerificationLog)
        .where(ClaimVerificationLog.query_id == query_id)
        .order_by(ClaimVerificationLog.claim_index.asc())
    ).all()

    return {
        "id": row.id,
        "question": row.question,
        "retrieval_mode": row.retrieval_mode,
        "chunking_strategy": row.chunking_strategy,
        "provider": row.provider,
        "model_name": row.model_name,
        "answer": row.answer,
        "abstained": row.abstained,
        "abstention_reason": row.abstention_reason,
        "groundedness_score": row.groundedness_score,
        "citation_validity_rate": row.citation_validity_rate,
        "injection_detected": row.injection_detected,
        "injection_warnings": json.loads(row.injection_warnings_json or "[]"),
        "raw_model_output": row.raw_model_output,
        "latency_ms": json.loads(row.latency_json or "{}"),
        "prompt_tokens": row.prompt_tokens,
        "completion_tokens": row.completion_tokens,
        "total_tokens": row.total_tokens,
        "user_feedback": row.user_feedback,
        "feedback_comment": row.feedback_comment,
        "created_at": row.created_at.isoformat(),
        "candidates": [
            {
                "chunk_id": c.chunk_id,
                "doc_code": c.doc_code,
                "doc_title": c.doc_title,
                "section_heading": c.section_heading,
                "page_number": c.page_number,
                "bm25_rank": c.bm25_rank,
                "bm25_score": c.bm25_score,
                "dense_rank": c.dense_rank,
                "dense_score": c.dense_score,
                "rrf_rank": c.rrf_rank,
                "rrf_score": c.rrf_score,
                "rerank_rank": c.rerank_rank,
                "rerank_score": c.rerank_score,
                "rerank_delta": c.rerank_delta,
                "selected_for_context": c.selected_for_context,
                "has_injection_pattern": c.has_injection_pattern,
                "snippet": c.snippet,
            }
            for c in candidates
        ],
        "claims": [
            {
                "claim_index": cl.claim_index,
                "claim_text": cl.claim_text,
                "cited_chunk_ids": json.loads(cl.cited_chunk_ids_json or "[]"),
                "supporting_quote": cl.supporting_quote,
                "status": cl.status,
                "support_score": cl.support_score,
                "quote_match_score": cl.quote_match_score,
                "lexical_overlap_score": cl.lexical_overlap_score,
                "numeric_consistency_score": cl.numeric_consistency_score,
                "nli_entailment_score": cl.nli_entailment_score,
                "explanation": cl.explanation,
            }
            for cl in claims
        ],
    }


@router.post("/{query_id}/feedback", response_model=FeedbackResponse)
def submit_query_feedback(
    query_id: str,
    payload: FeedbackRequest,
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    row = db.get(QueryLog, query_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Query log not found.")
    row.user_feedback = payload.feedback
    row.feedback_comment = payload.comment
    db.commit()
    return FeedbackResponse(
        query_id=row.id,
        user_feedback=payload.feedback,
        feedback_comment=payload.comment,
    )
