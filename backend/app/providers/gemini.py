"""Optional Google Gemini generation provider (google-genai SDK, strict explicit opt-in)."""

from __future__ import annotations

import time
from typing import Any

from app.providers.base import (
    GROUNDED_SYSTEM_PROMPT,
    CloudProviderDisabledError,
    ProviderError,
    ProviderGenerationResult,
    StructuredAnswerOutput,
)
from app.providers.ollama import normalize_cited_chunk_ids


class GeminiGenerationProvider:
    """Official google-genai SDK provider strictly gated by ENABLE_CLOUD_PROVIDERS & GEMINI_API_KEY."""

    provider_name = "gemini"

    def __init__(
        self,
        enable_cloud_providers: bool,
        api_key: str,
        model: str = "gemini-2.5-flash",
    ) -> None:
        self.enable_cloud_providers = enable_cloud_providers
        self.api_key = api_key.strip()
        self.model = model

    def _assert_opted_in(self) -> None:
        if not self.enable_cloud_providers:
            raise CloudProviderDisabledError(
                "Cloud provider 'gemini' is blocked because ENABLE_CLOUD_PROVIDERS is false."
            )
        if not self.api_key:
            raise CloudProviderDisabledError(
                "Cloud provider 'gemini' is blocked because GEMINI_API_KEY is not configured."
            )

    def generate(
        self,
        question: str,
        passages: list[dict[str, Any]],
        context_xml: str,
    ) -> ProviderGenerationResult:
        self._assert_opted_in()
        t0 = time.perf_counter()

        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=self.api_key)
            chunk_id_list = ", ".join(str(p["chunk_id"]) for p in passages)
            user_prompt = (
                f"Question: {question}\n\n"
                f"Valid chunk_id values: [{chunk_id_list}]\n\n"
                f"{context_xml}"
            )
            response = client.models.generate_content(
                model=self.model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=GROUNDED_SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    response_schema=StructuredAnswerOutput,
                    temperature=0.0,
                ),
            )
            raw_text = str(response.text or "")
            parsed = response.parsed
            if isinstance(parsed, StructuredAnswerOutput):
                structured = parsed
            else:
                structured = StructuredAnswerOutput.model_validate_json(raw_text)
            structured = normalize_cited_chunk_ids(structured, passages)

            usage = getattr(response, "usage_metadata", None)
            prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
            completion_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
            total_tokens = int(getattr(usage, "total_token_count", prompt_tokens + completion_tokens) or 0)

            return ProviderGenerationResult(
                structured=structured,
                raw_model_output=raw_text,
                model_name=self.model,
                provider_name=self.provider_name,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )
        except CloudProviderDisabledError:
            raise
        except Exception as exc:
            raise ProviderError(f"Gemini generation failed: {exc}") from exc
