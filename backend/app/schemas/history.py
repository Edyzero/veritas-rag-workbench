"""Query history, audit log, and user feedback schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HistoryListItem(BaseModel):
    id: str
    question: str
    retrieval_mode: str
    chunking_strategy: str
    provider: str
    model_name: str
    answer_preview: str
    abstained: bool
    groundedness_score: float
    citation_validity_rate: float
    injection_detected: bool
    total_ms: float
    total_tokens: int
    user_feedback: str | None = None
    feedback_comment: str | None = None
    created_at: datetime


class HistoryListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[HistoryListItem]


class FeedbackRequest(BaseModel):
    feedback: Literal["up", "down"]
    comment: str | None = Field(default=None, max_length=1000)


class FeedbackResponse(BaseModel):
    query_id: str
    user_feedback: str
    feedback_comment: str | None = None
