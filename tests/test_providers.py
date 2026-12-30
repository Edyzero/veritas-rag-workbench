"""Tests for generation providers: flattened schema, Ollama retries/errors, Gemini opt-in guard."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from app.config import Settings
from app.providers.base import (
    CloudProviderDisabledError,
    ProviderError,
    build_flattened_json_schema,
)
from app.providers.factory import get_generation_provider
from app.providers.gemini import GeminiGenerationProvider
from app.providers.ollama import OllamaGenerationProvider
from fastapi.testclient import TestClient


def test_flattened_json_schema_has_no_defs_or_refs() -> None:
    schema = build_flattened_json_schema()
    serialized = json.dumps(schema)
    assert "$defs" not in serialized
    assert "$ref" not in serialized
    assert set(schema["required"]) == {"answer", "abstained", "abstention_reason", "claims"}


def test_cloud_gemini_blocked_without_explicit_opt_in(client: TestClient) -> None:
    resp = client.post(
        "/api/query",
        json={
            "question": "What is ADR-001?",
            "provider": "gemini",
        },
    )
    assert resp.status_code == 403
    assert "ENABLE_CLOUD_PROVIDERS" in resp.json()["detail"]

    provider = GeminiGenerationProvider(enable_cloud_providers=True, api_key="")
    with pytest.raises(CloudProviderDisabledError, match="GEMINI_API_KEY"):
        provider.generate("test?", [], "<UNTRUSTED_RETRIEVED_CONTEXT/>")


def test_fixture_provider_disabled_by_default() -> None:
    settings = Settings(enable_fixture_provider=False)
    with pytest.raises(ProviderError, match="ENABLE_FIXTURE_PROVIDER"):
        get_generation_provider(settings, "fixture")


def test_ollama_provider_parses_structured_output_and_handles_invalid_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    passages = [
        {
            "chunk_id": "ADR-001::structural::000::abc123",
            "doc_code": "ADR-001",
            "doc_title": "Kafka KRaft",
            "section_heading": "2. Decision",
            "context_text": "Helios runs 5 dedicated KRaft controller nodes.",
        }
    ]

    valid_json = json.dumps(
        {
            "answer": "Helios runs 5 dedicated KRaft controller nodes [1].",
            "abstained": False,
            "abstention_reason": None,
            "claims": [
                {
                    "claim_text": "Helios runs 5 dedicated KRaft controller nodes.",
                    "cited_chunk_ids": ["1"],  # shorthand resolved to exact chunk_id
                    "supporting_quote": "5 dedicated KRaft controller nodes",
                }
            ],
        }
    )

    class MockResp:
        def __init__(self, content: str) -> None:
            self._content = content

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {
                "message": {"content": self._content},
                "prompt_eval_count": 120,
                "eval_count": 40,
            }

    class MockClientSuccess:
        def __init__(self, **_kwargs: Any) -> None:
            pass

        def __enter__(self) -> MockClientSuccess:
            return self

        def __exit__(self, *_args: Any) -> None:
            return None

        def post(self, *_args: Any, **_kwargs: Any) -> MockResp:
            return MockResp(valid_json)

    monkeypatch.setattr(httpx, "Client", MockClientSuccess)
    prov = OllamaGenerationProvider(max_retries=1)
    res = prov.generate("How many controllers?", passages, "<UNTRUSTED_RETRIEVED_CONTEXT/>")
    assert res.structured.abstained is False
    assert res.structured.claims[0].cited_chunk_ids == ["ADR-001::structural::000::abc123"]
    assert res.total_tokens == 160
    assert res.raw_model_output == valid_json

    # Simulate timeout / invalid JSON exhaustion
    class MockClientFail(MockClientSuccess):
        def post(self, *_args: Any, **_kwargs: Any) -> MockResp:
            return MockResp("not valid json {{{")

    monkeypatch.setattr(httpx, "Client", MockClientFail)
    with pytest.raises(ProviderError, match="Ollama generation failed"):
        prov.generate("How many controllers?", passages, "<UNTRUSTED_RETRIEVED_CONTEXT/>")


def test_wrapped_prose_respects_paragraphs_and_tables() -> None:
    from app.providers.extractive import _extract_sentences

    sentences = _extract_sentences(
        "A project inherits its default settings from\nthe current directory.\n\n"
        "This paragraph ends without punctuation\n\n"
        "another paragraph begins here.\n"
        "| Profile | Duration |\n| Default | 30 days |"
    )
    assert sentences == [
        "A project inherits its default settings from the current directory.",
        "This paragraph ends without punctuation",
        "another paragraph begins here.",
        "| Default | 30 days |",
    ]
