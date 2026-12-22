"""Health check and model provider inspection endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Document, DocumentChunk, QueryLog
from app.dependencies import AppContainer, get_container, get_db
from app.providers.factory import inspect_provider_statuses

router = APIRouter(tags=["system"])


@router.get("/health")
def health_check(
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    doc_count = db.scalar(select(func.count(Document.id))) or 0
    query_count = db.scalar(select(func.count(QueryLog.id))) or 0
    strategy_rows = db.execute(
        select(DocumentChunk.strategy, func.count(DocumentChunk.id)).group_by(DocumentChunk.strategy)
    ).all()
    chunks_by_strategy = {str(s): int(c) for s, c in strategy_rows}

    settings = container.settings
    return {
        "status": "ok",
        "app_name": settings.app_name,
        "environment": settings.app_env,
        "database_dialect": container.db_manager.engine.dialect.name,
        "document_count": int(doc_count),
        "query_count": int(query_count),
        "chunks_by_strategy": chunks_by_strategy,
        "embedder_backend": settings.embedder_backend,
        "embedding_model": settings.embedding_model_name,
        "reranker_backend": settings.reranker_backend,
        "reranker_model": settings.reranker_model_name,
        "nli_verifier_enabled": settings.verifier_nli_enabled,
        "cloud_providers_enabled": settings.enable_cloud_providers,
    }


@router.get("/providers")
def list_providers(
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    return {
        "default_provider": container.settings.default_generation_provider,
        "providers": inspect_provider_statuses(container.settings),
    }
