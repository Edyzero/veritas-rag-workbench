"""Tests for independent claim-level citation verification and abstention policy."""

from __future__ import annotations

from app.providers.base import StructuredClaim
from app.verification.verifier import IndependentClaimVerifier
from fastapi.testclient import TestClient


def test_independent_claim_verifier_distinguishes_supported_and_unsupported() -> None:
    verifier = IndependentClaimVerifier(nli_enabled=False)
    passage_map = {
        "SPEC-001::structural::000": (
            "The Enterprise plan tier allows 12,000 req/min sustained rate limit, "
            "2,400 req/10s burst cap, and 500 concurrent streams."
        )
    }

    supported_claim = StructuredClaim(
        claim_text="The Enterprise tier allows 12,000 req/min sustained and 2,400 req/10s burst cap.",
        cited_chunk_ids=["SPEC-001::structural::000"],
        supporting_quote="Enterprise plan tier allows 12,000 req/min sustained rate limit",
    )
    hallucinated_num_claim = StructuredClaim(
        claim_text="The Enterprise tier allows 95,000 req/min sustained and 9,999 concurrent streams.",
        cited_chunk_ids=["SPEC-001::structural::000"],
        supporting_quote="95,000 req/min sustained",
    )
    invalid_citation_claim = StructuredClaim(
        claim_text="Enterprise allows unlimited requests.",
        cited_chunk_ids=["NONEXISTENT::chunk::999"],
        supporting_quote="unlimited requests",
    )

    summary = verifier.verify_claims(
        claims=[supported_claim, hallucinated_num_claim, invalid_citation_claim],
        passage_map=passage_map,
    )
    assert summary.claims[0].status == "SUPPORTED"
    assert summary.claims[1].status == "UNSUPPORTED"
    assert summary.claims[1].numeric_consistency_score == 0.0
    assert summary.claims[2].status == "UNSUPPORTED"
    assert summary.supported_count == 1
    assert summary.unsupported_count == 2
    assert 0.60 < summary.citation_validity_rate < 0.70  # 2 valid refs out of 3


def test_abstention_enforced_on_unanswerable_and_hallucinated_fixture(client: TestClient) -> None:
    # Out-of-scope unanswerable query
    resp = client.post(
        "/api/query",
        json={
            "question": "What blockchain consensus algorithm secures the Helios stablecoin?",
            "retrieval_mode": "hybrid_rerank",
            "chunking_strategy": "structural",
            "provider": "extractive",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["abstained"] is True
    assert data["abstention_reason"]

    # Fixture provider simulates hallucinated unsupported claim -> verifier forces abstention
    resp2 = client.post(
        "/api/query",
        json={
            "question": "simulate_hallucination Enterprise API rate limit SPEC-001",
            "retrieval_mode": "hybrid_rerank",
            "chunking_strategy": "structural",
            "provider": "fixture",
        },
    )
    assert resp2.status_code == 200
    d2 = resp2.json()
    assert d2["abstained"] is True
    assert d2["unsupported_claims"] == 1
    assert d2["groundedness_score"] == 0.0
