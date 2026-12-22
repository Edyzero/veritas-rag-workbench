"""Shared pytest fixtures for offline deterministic backend testing."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def offline_settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{(tmp_path / 'test_veritas.db').as_posix()}",
        upload_dir=str(tmp_path / "uploads"),
        corpus_auto_seed_dir=str(REPO_ROOT / "data" / "samples"),
        eval_report_path=str(tmp_path / "missing_eval.json"),
        embedder_backend="hash",
        reranker_backend="lexical",
        verifier_nli_enabled=False,
        enable_cloud_providers=False,
        gemini_api_key="",
        enable_fixture_provider=True,
        max_upload_size_mb=2,
        max_pdf_pages=20,
        rate_limit_requests_per_minute=500,
    )


@pytest.fixture()
def client(offline_settings: Settings) -> Iterator[TestClient]:
    app = create_app(settings_override=offline_settings)
    with TestClient(app) as c:
        yield c
