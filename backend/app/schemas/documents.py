"""Document and chunk schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ChunkingStrategy = Literal["fixed", "structural", "parent_child"]


class DocumentSummary(BaseModel):
    id: str
    doc_code: str
    filename: str
    file_format: str
    title: str
    category: str
    version: str
    status: str
    effective_date: str
    sha256: str
    size_bytes: int
    page_count: int
    char_count: int
    has_prompt_injection_flag: bool
    chunk_counts: dict[str, int] = Field(default_factory=dict)
    created_at: datetime


class DocumentDetail(DocumentSummary):
    raw_text_preview: str


class ChunkResponse(BaseModel):
    id: str
    document_id: str
    doc_code: str
    strategy: str
    chunk_index: int
    section_heading: str
    page_number: int
    char_start: int
    char_end: int
    token_count: int
    text: str
    parent_chunk_id: str | None = None
    parent_text: str | None = None
    has_injection_pattern: bool


class UploadDocumentResponse(BaseModel):
    document: DocumentSummary
    created_new: bool
    message: str


class ReindexRequest(BaseModel):
    strategy: ChunkingStrategy = "structural"


class ReindexResponse(BaseModel):
    document_id: str
    strategy: str
    chunk_count: int
