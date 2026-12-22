"""Query, retrieval debugging, side-by-side comparison, and verification schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.documents import ChunkingStrategy

RetrievalMode = Literal["bm25", "dense", "hybrid_rrf", "hybrid_rerank"]


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    retrieval_mode: RetrievalMode = "hybrid_rerank"
    chunking_strategy: ChunkingStrategy = "structural"
    provider: str = "extractive"
    model: str | None = None
    top_k: int = Field(default=20, ge=3, le=50)
    top_n: int = Field(default=5, ge=1, le=12)


class RetrievalCandidateResponse(BaseModel):
    chunk_id: str
    document_id: str
    doc_code: str
    doc_title: str
    doc_status: str
    effective_date: str
    section_heading: str
    page_number: int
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
    has_injection_pattern: bool
    snippet: str


class CitationSourceResponse(BaseModel):
    citation_index: int
    chunk_id: str
    document_id: str
    doc_code: str
    doc_title: str
    doc_status: str
    effective_date: str
    section_heading: str
    page_number: int
    char_start: int
    char_end: int
    text: str
    context_text: str
    parent_chunk_id: str | None = None
    has_injection_pattern: bool
    rerank_score: float | None = None
    rrf_score: float = 0.0
    bm25_score: float = 0.0
    dense_score: float = 0.0


class VerifiedClaimResponse(BaseModel):
    claim_index: int
    claim_text: str
    cited_chunk_ids: list[str]
    valid_cited_chunk_ids: list[str]
    supporting_quote: str
    status: Literal["SUPPORTED", "PARTIAL", "UNSUPPORTED"]
    support_score: float
    quote_match_score: float
    lexical_overlap_score: float
    numeric_consistency_score: float
    nli_entailment_score: float | None = None
    explanation: str


class LatencyBreakdown(BaseModel):
    embed_ms: float
    bm25_ms: float
    dense_ms: float
    rrf_ms: float
    rerank_ms: float
    generate_ms: float
    verify_ms: float
    total_ms: float


class QueryResponse(BaseModel):
    query_id: str
    question: str
    retrieval_mode: str
    chunking_strategy: str
    provider: str
    model_name: str
    answer: str
    abstained: bool
    abstention_reason: str | None
    low_evidence_warning: bool
    groundedness_score: float
    citation_validity_rate: float
    supported_claims: int
    partial_claims: int
    unsupported_claims: int
    injection_detected: bool
    injection_warnings: list[str]
    citation_sources: list[CitationSourceResponse]
    claims: list[VerifiedClaimResponse]
    retrieval_candidates: list[RetrievalCandidateResponse]
    latency_ms: LatencyBreakdown
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    raw_model_output: str
    created_at: datetime


class RetrievalDebugRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    retrieval_mode: RetrievalMode = "hybrid_rerank"
    chunking_strategy: ChunkingStrategy = "structural"
    top_k: int = Field(default=20, ge=3, le=50)
    top_n: int = Field(default=5, ge=1, le=12)


class RetrievalDebugResponse(BaseModel):
    question: str
    retrieval_mode: str
    chunking_strategy: str
    top_score: float
    used_neural_reranker: bool
    embed_ms: float
    bm25_ms: float
    dense_ms: float
    rrf_ms: float
    rerank_ms: float
    candidates: list[RetrievalCandidateResponse]


class CompareConfigItem(BaseModel):
    label: str = Field(..., min_length=1, max_length=80)
    retrieval_mode: RetrievalMode = "hybrid_rerank"
    chunking_strategy: ChunkingStrategy = "structural"
    top_n: int = Field(default=5, ge=1, le=10)


class CompareRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    left: CompareConfigItem
    right: CompareConfigItem


class CompareSideResult(BaseModel):
    label: str
    retrieval_mode: str
    chunking_strategy: str
    top_score: float
    total_retrieval_ms: float
    selected_doc_codes: list[str]
    candidates: list[RetrievalCandidateResponse]


class CompareResponse(BaseModel):
    question: str
    left: CompareSideResult
    right: CompareSideResult
    doc_overlap_ratio: float
