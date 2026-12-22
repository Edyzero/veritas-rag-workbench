"""Explicitly labeled Fixture provider strictly for automated unit tests."""

from __future__ import annotations

import json
import time
from typing import Any

from app.providers.base import (
    ProviderError,
    ProviderGenerationResult,
    StructuredAnswerOutput,
    StructuredClaim,
)


class FixtureGenerationProvider:
    """Deterministic fixture provider gated by ENABLE_FIXTURE_PROVIDER=true (tests only)."""

    provider_name = "fixture"
    model_name = "test-fixture-v1"

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def generate(
        self,
        question: str,
        passages: list[dict[str, Any]],
        context_xml: str,
    ) -> ProviderGenerationResult:
        if not self.enabled:
            raise ProviderError(
                "Fixture provider is disabled. Set ENABLE_FIXTURE_PROVIDER=true only in automated tests."
            )
        t0 = time.perf_counter()
        lower_q = question.lower()

        if "unanswerable" in lower_q or "quantum" in lower_q or not passages:
            structured = StructuredAnswerOutput(
                answer="Fixture abstention: insufficient evidence in retrieved documents.",
                abstained=True,
                abstention_reason="Fixture simulated abstention.",
                claims=[],
            )
        elif "simulate_hallucination" in lower_q:
            cid = str(passages[0]["chunk_id"])
            structured = StructuredAnswerOutput(
                answer="Helios guarantees 99.9999% uptime on Mars satellite clusters at $999,999/sec [1].",
                abstained=False,
                abstention_reason=None,
                claims=[
                    StructuredClaim(
                        claim_text="Helios guarantees 99.9999% uptime on Mars satellite clusters at $999,999/sec.",
                        cited_chunk_ids=[cid],
                        supporting_quote="nonexistent fabricated quote from mars cluster",
                    )
                ],
            )
        else:
            p0 = passages[0]
            snippet = str(p0["context_text"]).strip().splitlines()[0][:180]
            structured = StructuredAnswerOutput(
                answer=f"{snippet} [1]",
                abstained=False,
                abstention_reason=None,
                claims=[
                    StructuredClaim(
                        claim_text=snippet,
                        cited_chunk_ids=[str(p0["chunk_id"])],
                        supporting_quote=snippet,
                    )
                ],
            )

        return ProviderGenerationResult(
            structured=structured,
            raw_model_output=json.dumps(structured.model_dump(), indent=2),
            model_name=self.model_name,
            provider_name=self.provider_name,
            prompt_tokens=42,
            completion_tokens=24,
            total_tokens=66,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
