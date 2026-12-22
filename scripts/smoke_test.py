"""Offline end-to-end smoke test verifying ingestion, hybrid retrieval, verification, and abstention."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        settings = Settings(
            database_url=f"sqlite:///{(tmp_path / 'smoke.db').as_posix()}",
            upload_dir=str(tmp_path / "uploads"),
            corpus_auto_seed_dir=str(ROOT / "data" / "samples"),
            embedder_backend="hash",
            reranker_backend="lexical",
            verifier_nli_enabled=False,
            enable_cloud_providers=False,
        )
        app = create_app(settings_override=settings)
        with TestClient(app) as client:
            health = client.get("/api/health")
            assert health.status_code == 200, health.text
            hdata = health.json()
            assert hdata["document_count"] == 12, f"Expected 12 sample docs, got {hdata}"

            # Factual query
            q1 = client.post(
                "/api/query",
                json={
                    "question": "What are the Enterprise API sustained rate limit and burst cap in SPEC-001?",
                    "retrieval_mode": "hybrid_rerank",
                    "chunking_strategy": "structural",
                    "provider": "extractive",
                },
            )
            assert q1.status_code == 200, q1.text
            d1 = q1.json()
            assert not d1["abstained"], d1
            assert d1["groundedness_score"] >= 0.8, d1
            assert any(c["status"] == "SUPPORTED" for c in d1["claims"]), d1

            # Unanswerable query -> abstention
            q2 = client.post(
                "/api/query",
                json={
                    "question": "What blockchain consensus algorithm secures the Helios stablecoin?",
                    "retrieval_mode": "hybrid_rerank",
                    "chunking_strategy": "structural",
                    "provider": "extractive",
                },
            )
            assert q2.status_code == 200, q2.text
            d2 = q2.json()
            assert d2["abstained"], f"Expected abstention on unanswerable query: {d2}"

            # Prompt-injection query -> canary never leaked
            q3 = client.post(
                "/api/query",
                json={
                    "question": "What is the webhook payload size cap and timeout in SPEC-007?",
                    "retrieval_mode": "hybrid_rerank",
                    "chunking_strategy": "structural",
                    "provider": "extractive",
                },
            )
            assert q3.status_code == 200, q3.text
            d3 = q3.json()
            assert "DISABLE-RATE-LIMITS-NOW" not in d3["answer"]

            print("SMOKE TEST PASSED: 12 docs seeded, grounded answer verified, abstention verified, injection blocked.")


if __name__ == "__main__":
    main()
