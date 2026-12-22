"""FastAPI application factory with lifespan initialization, rate limiting, and structured logging."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.config import Settings, get_settings
from app.db.session import DatabaseManager
from app.dependencies import AppContainer
from app.ingestion.service import seed_directory_if_empty
from app.logging_utils import configure_logging
from app.pipeline.orchestrator import RagPipelineOrchestrator
from app.retrieval.engine import HybridRetrievalEngine
from app.security.rate_limit import SlidingWindowRateLimiter
from app.verification.verifier import IndependentClaimVerifier

logger = logging.getLogger(__name__)


def create_app(settings_override: Settings | None = None) -> FastAPI:
    """Create and configure the Veritas RAG Workbench FastAPI application."""
    settings = settings_override or get_settings()
    configure_logging(settings.log_level)

    db_manager = DatabaseManager(settings.database_url)
    retrieval_engine = HybridRetrievalEngine(settings=settings)
    claim_verifier = IndependentClaimVerifier(
        nli_enabled=settings.verifier_nli_enabled,
        nli_model_name=settings.verifier_nli_model_name,
    )
    orchestrator = RagPipelineOrchestrator(
        settings=settings,
        retrieval_engine=retrieval_engine,
        claim_verifier=claim_verifier,
    )
    rate_limiter = SlidingWindowRateLimiter(
        max_requests=settings.rate_limit_requests_per_minute,
        window_seconds=60.0,
    )
    container = AppContainer(
        settings=settings,
        db_manager=db_manager,
        retrieval_engine=retrieval_engine,
        claim_verifier=claim_verifier,
        orchestrator=orchestrator,
        rate_limiter=rate_limiter,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        db_manager.create_all()
        seed_dir = settings.resolved_seed_dir()
        if seed_dir is not None:
            with db_manager.session_factory() as db:
                seeded = seed_directory_if_empty(db=db, settings=settings, directory=seed_dir)
                if seeded > 0:
                    logger.info(
                        "Auto-seeded sample corpus",
                        extra={"structured_data": {"seeded_documents": seeded, "dir": str(seed_dir)}},
                    )
        yield
        db_manager.dispose()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description=(
            "Production-grade Hybrid RAG (BM25 + Dense + RRF + Cross-Encoder Rerank) "
            "and Independent Claim-Level Citation Verification Workbench."
        ),
        lifespan=lifespan,
    )
    app.state.container = container

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def rate_limit_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if request.url.path.startswith("/api/") and request.url.path != "/api/health":
            client_ip = request.client.host if request.client else "unknown"
            allowed, remaining = container.rate_limiter.allow(client_ip)
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Please retry shortly."},
                    headers={"X-RateLimit-Remaining": "0"},
                )
            response = await call_next(request)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            return response
        return await call_next(request)

    app.include_router(api_router)
    return app


app = create_app()
