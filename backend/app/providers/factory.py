"""Provider registry, selection, and live status inspection."""

from __future__ import annotations

from typing import Any

from app.config import Settings
from app.providers.base import BaseGenerationProvider, CloudProviderDisabledError, ProviderError
from app.providers.extractive import DeterministicExtractiveProvider
from app.providers.fixture import FixtureGenerationProvider
from app.providers.gemini import GeminiGenerationProvider
from app.providers.ollama import OllamaGenerationProvider


def get_generation_provider(
    settings: Settings,
    provider_name: str,
    model_override: str | None = None,
) -> BaseGenerationProvider:
    """Instantiate the requested generation provider enforcing opt-in security gates."""
    name = provider_name.strip().lower()
    if name == "extractive":
        return DeterministicExtractiveProvider()
    if name == "ollama":
        return OllamaGenerationProvider(
            base_url=settings.ollama_base_url,
            model=model_override or settings.ollama_model,
            timeout_seconds=settings.ollama_timeout_seconds,
            max_retries=settings.ollama_max_retries,
        )
    if name == "gemini":
        provider = GeminiGenerationProvider(
            enable_cloud_providers=settings.enable_cloud_providers,
            api_key=settings.gemini_api_key,
            model=model_override or settings.gemini_model,
        )
        if not settings.enable_cloud_providers or not settings.gemini_api_key.strip():
            raise CloudProviderDisabledError(
                "Gemini cloud provider requires ENABLE_CLOUD_PROVIDERS=true and GEMINI_API_KEY."
            )
        return provider
    if name == "fixture":
        if not settings.enable_fixture_provider:
            raise ProviderError("Fixture provider is only permitted when ENABLE_FIXTURE_PROVIDER=true.")
        return FixtureGenerationProvider(enabled=True)
    raise ProviderError(
        f"Unknown provider '{provider_name}'. Supported: extractive, ollama, gemini."
    )


def inspect_provider_statuses(settings: Settings) -> list[dict[str, Any]]:
    """Return live availability status for all configured providers without leaking secrets."""
    ollama_models = OllamaGenerationProvider.list_local_models(settings.ollama_base_url)
    gemini_ready = bool(settings.enable_cloud_providers and settings.gemini_api_key.strip())

    statuses: list[dict[str, Any]] = [
        {
            "provider": "extractive",
            "label": "Deterministic Extractive Baseline",
            "available": True,
            "is_cloud": False,
            "default_model": DeterministicExtractiveProvider.model_name,
            "models": [DeterministicExtractiveProvider.model_name],
            "status_note": "Offline zero-LLM baseline with exact verbatim citations.",
        },
        {
            "provider": "ollama",
            "label": "Local Ollama (Structured JSON)",
            "available": len(ollama_models) > 0,
            "is_cloud": False,
            "default_model": settings.ollama_model,
            "models": ollama_models,
            "status_note": (
                f"Connected locally ({len(ollama_models)} model(s) installed)."
                if ollama_models
                else "Ollama service unavailable at configured OLLAMA_BASE_URL."
            ),
        },
        {
            "provider": "gemini",
            "label": "Google Gemini API (Opt-In Cloud)",
            "available": gemini_ready,
            "is_cloud": True,
            "default_model": settings.gemini_model,
            "models": [settings.gemini_model] if gemini_ready else [],
            "status_note": (
                "Cloud opt-in active (ENABLE_CLOUD_PROVIDERS=true)."
                if gemini_ready
                else "NOT_TESTED / Disabled (requires ENABLE_CLOUD_PROVIDERS=true and GEMINI_API_KEY)."
            ),
        },
    ]

    if settings.enable_fixture_provider:
        statuses.append(
            {
                "provider": "fixture",
                "label": "Automated Test Fixture",
                "available": True,
                "is_cloud": False,
                "default_model": "test-fixture-v1",
                "models": ["test-fixture-v1"],
                "status_note": "Explicit test-only fixture provider enabled.",
            }
        )
    return statuses
