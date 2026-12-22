"""Initial Veritas RAG Workbench schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2025-09-15 00:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "documents",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("doc_code", sa.String(length=64), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("storage_filename", sa.String(length=255), nullable=False),
        sa.Column("file_format", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("effective_date", sa.String(length=32), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=False),
        sa.Column("char_count", sa.Integer(), nullable=False),
        sa.Column("has_prompt_injection_flag", sa.Boolean(), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("metadata_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_documents_doc_code", "documents", ["doc_code"])
    op.create_index("ix_documents_filename", "documents", ["filename"])
    op.create_index("ix_documents_sha256", "documents", ["sha256"])

    op.create_table(
        "document_chunks",
        sa.Column("id", sa.String(length=128), primary_key=True),
        sa.Column(
            "document_id",
            sa.String(length=36),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("doc_code", sa.String(length=64), nullable=False),
        sa.Column("strategy", sa.String(length=32), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("section_heading", sa.String(length=255), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("char_start", sa.Integer(), nullable=False),
        sa.Column("char_end", sa.Integer(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("parent_chunk_id", sa.String(length=128), nullable=True),
        sa.Column("parent_text", sa.Text(), nullable=True),
        sa.Column("has_injection_pattern", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_document_chunks_document_id", "document_chunks", ["document_id"])
    op.create_index("ix_document_chunks_doc_code", "document_chunks", ["doc_code"])
    op.create_index("ix_document_chunks_strategy", "document_chunks", ["strategy"])

    op.create_table(
        "query_logs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("retrieval_mode", sa.String(length=32), nullable=False),
        sa.Column("chunking_strategy", sa.String(length=32), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("abstained", sa.Boolean(), nullable=False),
        sa.Column("abstention_reason", sa.Text(), nullable=True),
        sa.Column("groundedness_score", sa.Float(), nullable=False),
        sa.Column("citation_validity_rate", sa.Float(), nullable=False),
        sa.Column("injection_detected", sa.Boolean(), nullable=False),
        sa.Column("injection_warnings_json", sa.Text(), nullable=False),
        sa.Column("raw_model_output", sa.Text(), nullable=False),
        sa.Column("latency_json", sa.Text(), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False),
        sa.Column("completion_tokens", sa.Integer(), nullable=False),
        sa.Column("total_tokens", sa.Integer(), nullable=False),
        sa.Column("user_feedback", sa.String(length=16), nullable=True),
        sa.Column("feedback_comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_query_logs_created_at", "query_logs", ["created_at"])

    op.create_table(
        "retrieval_candidate_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "query_id",
            sa.String(length=36),
            sa.ForeignKey("query_logs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chunk_id", sa.String(length=128), nullable=False),
        sa.Column("doc_code", sa.String(length=64), nullable=False),
        sa.Column("doc_title", sa.String(length=512), nullable=False),
        sa.Column("section_heading", sa.String(length=255), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("bm25_rank", sa.Integer(), nullable=True),
        sa.Column("bm25_score", sa.Float(), nullable=False),
        sa.Column("dense_rank", sa.Integer(), nullable=True),
        sa.Column("dense_score", sa.Float(), nullable=False),
        sa.Column("rrf_rank", sa.Integer(), nullable=True),
        sa.Column("rrf_score", sa.Float(), nullable=False),
        sa.Column("rerank_rank", sa.Integer(), nullable=True),
        sa.Column("rerank_score", sa.Float(), nullable=True),
        sa.Column("rerank_delta", sa.Integer(), nullable=True),
        sa.Column("selected_for_context", sa.Boolean(), nullable=False),
        sa.Column("has_injection_pattern", sa.Boolean(), nullable=False),
        sa.Column("snippet", sa.Text(), nullable=False),
    )
    op.create_index("ix_retrieval_candidate_logs_query_id", "retrieval_candidate_logs", ["query_id"])

    op.create_table(
        "claim_verification_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "query_id",
            sa.String(length=36),
            sa.ForeignKey("query_logs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("claim_index", sa.Integer(), nullable=False),
        sa.Column("claim_text", sa.Text(), nullable=False),
        sa.Column("cited_chunk_ids_json", sa.Text(), nullable=False),
        sa.Column("supporting_quote", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("support_score", sa.Float(), nullable=False),
        sa.Column("quote_match_score", sa.Float(), nullable=False),
        sa.Column("lexical_overlap_score", sa.Float(), nullable=False),
        sa.Column("numeric_consistency_score", sa.Float(), nullable=False),
        sa.Column("nli_entailment_score", sa.Float(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=False),
    )
    op.create_index("ix_claim_verification_logs_query_id", "claim_verification_logs", ["query_id"])


def downgrade() -> None:
    op.drop_table("claim_verification_logs")
    op.drop_table("retrieval_candidate_logs")
    op.drop_table("query_logs")
    op.drop_table("document_chunks")
    op.drop_table("documents")
