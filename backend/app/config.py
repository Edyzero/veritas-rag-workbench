"""Environment-based application configuration for Veritas RAG Workbench."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Strongly typed environment configuration."""

    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "Veritas RAG Workbench"
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Storage & Database
    database_url: str = Field(
        default=f"sqlite:///{(BACKEND_DIR / 'data' / 'veritas.db').as_posix()}"
    )
    upload_dir: str = Field(default=str(BACKEND_DIR / "data" / "uploads"))
    corpus_auto_seed_dir: str = Field(default=str(REPO_ROOT / "data" / "samples"))
    eval_report_path: str = Field(default=str(REPO_ROOT / "reports" / "evaluation.json"))

    # Security & Limits
    max_upload_size_mb: int = 10
    max_pdf_pages: int = 100
    rate_limit_requests_per_minute: int = 120

    # Retrieval & ML Models
    embedder_backend: str = "sentence_transformers"  # "sentence_transformers" | "hash"
    embedding_model_name: str = "BAAI/bge-small-en-v1.5"
    reranker_backend: str = "cross_encoder"  # "cross_encoder" | "lexical"
    reranker_model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    verifier_nli_enabled: bool = True
    verifier_nli_model_name: str = "cross-encoder/nli-MiniLM2-L6-H768"

    # Retrieval Defaults
    default_chunking_strategy: str = "structural"
    default_retrieval_mode: str = "hybrid_rerank"
    rrf_k: int = 60
    rrf_bm25_weight: float = 1.0
    rrf_dense_weight: float = 1.0
    retrieval_top_k_candidates: int = 20
    retrieval_top_n_rerank: int = 5

    # Abstention Policy Thresholds (calibrated strictly on 60-item Dev split)
    min_rerank_score_threshold: float = -0.5
    min_lexical_rerank_threshold: float = 0.22
    min_groundedness_threshold: float = 0.45

    # Providers
    default_generation_provider: str = "extractive"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2:latest"
    ollama_timeout_seconds: float = 90.0
    ollama_max_retries: int = 2

    # Strict Opt-In Cloud Providers
    enable_cloud_providers: bool = False
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # Explicit Automated Test Fixture Mode
    enable_fixture_provider: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    def resolved_upload_dir(self) -> Path:
        p = Path(self.upload_dir)
        if not p.is_absolute():
            p = (BACKEND_DIR / p).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    def resolved_seed_dir(self) -> Path | None:
        if not self.corpus_auto_seed_dir:
            return None
        p = Path(self.corpus_auto_seed_dir)
        if not p.is_absolute():
            p = (BACKEND_DIR / p).resolve()
        return p if p.exists() else None

    def resolved_eval_report_path(self) -> Path:
        p = Path(self.eval_report_path)
        if not p.is_absolute():
            p = (BACKEND_DIR / p).resolve()
        return p


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
