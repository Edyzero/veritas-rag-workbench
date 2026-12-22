"""SQLAlchemy 2.0 ORM models for Veritas RAG Workbench."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


class Document(Base):
    """Ingested corpus document with SHA-256 hash and metadata."""

    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    doc_code: Mapped[str] = mapped_column(String(64), index=True)
    filename: Mapped[str] = mapped_column(String(255), index=True)
    storage_filename: Mapped[str] = mapped_column(String(255))
    file_format: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(String(512))
    category: Mapped[str] = mapped_column(String(64), default="general")
    version: Mapped[str] = mapped_column(String(32), default="1.0")
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")
    effective_date: Mapped[str] = mapped_column(String(32), default="")
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    size_bytes: Mapped[int] = mapped_column(Integer)
    page_count: Mapped[int] = mapped_column(Integer, default=1)
    char_count: Mapped[int] = mapped_column(Integer, default=0)
    has_prompt_injection_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    raw_text: Mapped[str] = mapped_column(Text)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    chunks: Mapped[list[DocumentChunk]] = relationship(
        "DocumentChunk", back_populates="document", cascade="all, delete-orphan"
    )


class DocumentChunk(Base):
    """Indexed document chunk across selectable chunking strategies."""

    __tablename__ = "document_chunks"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    document_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    doc_code: Mapped[str] = mapped_column(String(64), index=True)
    strategy: Mapped[str] = mapped_column(String(32), index=True)
    chunk_index: Mapped[int] = mapped_column(Integer)
    section_heading: Mapped[str] = mapped_column(String(255), default="Document Root")
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    char_start: Mapped[int] = mapped_column(Integer, default=0)
    char_end: Mapped[int] = mapped_column(Integer, default=0)
    token_count: Mapped[int] = mapped_column(Integer, default=0)
    text: Mapped[str] = mapped_column(Text)
    parent_chunk_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    parent_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    has_injection_pattern: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    document: Mapped[Document] = relationship("Document", back_populates="chunks")


class QueryLog(Base):
    """Persisted query execution, answer, verification telemetry, and feedback."""

    __tablename__ = "query_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    question: Mapped[str] = mapped_column(Text)
    retrieval_mode: Mapped[str] = mapped_column(String(32), index=True)
    chunking_strategy: Mapped[str] = mapped_column(String(32), index=True)
    provider: Mapped[str] = mapped_column(String(32), index=True)
    model_name: Mapped[str] = mapped_column(String(128))
    answer: Mapped[str] = mapped_column(Text)
    abstained: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    abstention_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    groundedness_score: Mapped[float] = mapped_column(Float, default=0.0)
    citation_validity_rate: Mapped[float] = mapped_column(Float, default=0.0)
    injection_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    injection_warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    raw_model_output: Mapped[str] = mapped_column(Text, default="")
    latency_json: Mapped[str] = mapped_column(Text, default="{}")
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    user_feedback: Mapped[str | None] = mapped_column(String(16), nullable=True)
    feedback_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    candidates: Mapped[list[RetrievalCandidateLog]] = relationship(
        "RetrievalCandidateLog", back_populates="query", cascade="all, delete-orphan"
    )
    claims: Mapped[list[ClaimVerificationLog]] = relationship(
        "ClaimVerificationLog", back_populates="query", cascade="all, delete-orphan"
    )


class RetrievalCandidateLog(Base):
    """Per-stage retrieval trace (BM25 -> Dense -> RRF -> Reranker) for each query."""

    __tablename__ = "retrieval_candidate_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    query_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("query_logs.id", ondelete="CASCADE"), index=True
    )
    chunk_id: Mapped[str] = mapped_column(String(128))
    doc_code: Mapped[str] = mapped_column(String(64))
    doc_title: Mapped[str] = mapped_column(String(512))
    section_heading: Mapped[str] = mapped_column(String(255))
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    bm25_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bm25_score: Mapped[float] = mapped_column(Float, default=0.0)
    dense_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dense_score: Mapped[float] = mapped_column(Float, default=0.0)
    rrf_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rrf_score: Mapped[float] = mapped_column(Float, default=0.0)
    rerank_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rerank_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    rerank_delta: Mapped[int | None] = mapped_column(Integer, nullable=True)
    selected_for_context: Mapped[bool] = mapped_column(Boolean, default=False)
    has_injection_pattern: Mapped[bool] = mapped_column(Boolean, default=False)
    snippet: Mapped[str] = mapped_column(Text, default="")

    query: Mapped[QueryLog] = relationship("QueryLog", back_populates="candidates")


class ClaimVerificationLog(Base):
    """Independent claim-level citation verification result."""

    __tablename__ = "claim_verification_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    query_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("query_logs.id", ondelete="CASCADE"), index=True
    )
    claim_index: Mapped[int] = mapped_column(Integer)
    claim_text: Mapped[str] = mapped_column(Text)
    cited_chunk_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    supporting_quote: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32))  # SUPPORTED | PARTIAL | UNSUPPORTED
    support_score: Mapped[float] = mapped_column(Float, default=0.0)
    quote_match_score: Mapped[float] = mapped_column(Float, default=0.0)
    lexical_overlap_score: Mapped[float] = mapped_column(Float, default=0.0)
    numeric_consistency_score: Mapped[float] = mapped_column(Float, default=1.0)
    nli_entailment_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, default="")

    query: Mapped[QueryLog] = relationship("QueryLog", back_populates="claims")

    def to_summary(self) -> dict[str, Any]:
        return {
            "claim_index": self.claim_index,
            "claim_text": self.claim_text,
            "status": self.status,
            "support_score": self.support_score,
        }
