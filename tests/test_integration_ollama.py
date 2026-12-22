"""Opt-in integration test exercising live local Ollama structured JSON generation."""

from __future__ import annotations

import pytest
from app.providers.ollama import OllamaGenerationProvider
from fastapi.testclient import TestClient


@pytest.mark.integration_llm
def test_live_ollama_grounded_query(client: TestClient) -> None:
    models = OllamaGenerationProvider.list_local_models("http://127.0.0.1:11434")
    if "llama3.2:latest" not in models:
        pytest.skip("Local Ollama llama3.2:latest not available.")

    resp = client.post(
        "/api/query",
        json={
            "question": "Under active POL-001-v2, how many days are application debug logs retained in hot storage?",
            "retrieval_mode": "hybrid_rerank",
            "chunking_strategy": "structural",
            "provider": "ollama",
            "model": "llama3.2:latest",
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["provider"] == "ollama"
    assert data["abstained"] is False
    assert "30" in data["answer"]
    assert data["raw_model_output"]
