"""Application container and FastAPI dependency helpers."""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import dataclass

from fastapi import Request
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.session import DatabaseManager
from app.pipeline.orchestrator import RagPipelineOrchestrator
from app.retrieval.engine import HybridRetrievalEngine
from app.security.rate_limit import SlidingWindowRateLimiter
from app.verification.verifier import IndependentClaimVerifier


@dataclass
class AppContainer:
    settings: Settings
    db_manager: DatabaseManager
    retrieval_engine: HybridRetrievalEngine
    claim_verifier: IndependentClaimVerifier
    orchestrator: RagPipelineOrchestrator
    rate_limiter: SlidingWindowRateLimiter


def get_container(request: Request) -> AppContainer:
    container: AppContainer = request.app.state.container
    return container


def get_db(request: Request) -> Generator[Session, None, None]:
    container = get_container(request)
    yield from container.db_manager.get_session()
