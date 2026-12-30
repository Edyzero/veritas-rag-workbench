"""6-stage inspectable Hybrid RAG, Prompt-Injection Defense, and Claim Verification Orchestrator."""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import ClaimVerificationLog, QueryLog, RetrievalCandidateLog
from app.providers.base import ProviderGenerationResult, StructuredAnswerOutput
from app.providers.factory import get_generation_provider
from app.retrieval.engine import HybridRetrievalEngine, RetrievalCandidateTrace, RetrievalResult
from app.security.prompt_guard import build_untrusted_context_xml, detect_prompt_injection
from app.verification.abstention import (
    evaluate_post_verification_abstention,
    evaluate_pre_generation_abstention,
)
from app.verification.verifier import IndependentClaimVerifier, VerificationSummary


@dataclass
class PipelineExecutionOutput:
    query_id: str
    question: str
    retrieval_mode: str
    chunking_strategy: str
    provider: str
    model_name: str
    answer: str
    abstained: bool
    abstention_reason: str | None
    low_evidence_warning: bool
    groundedness_score: float
    citation_validity_rate: float
    injection_detected: bool
    injection_warnings: list[str]
    raw_model_output: str
    retrieval: RetrievalResult
    verification: VerificationSummary
    latency_ms: dict[str, float]
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    created_at: datetime
    citation_sources: list[dict[str, Any]] = field(default_factory=list)


class RagPipelineOrchestrator:
    """Executes all 6 stages and persists full audit telemetry to SQLite/PostgreSQL."""

    def __init__(
        self,
        settings: Settings,
        retrieval_engine: HybridRetrievalEngine,
        claim_verifier: IndependentClaimVerifier,
    ) -> None:
        self.settings = settings
        self.retrieval_engine = retrieval_engine
        self.claim_verifier = claim_verifier

    def _passage_dicts(self, selected: list[RetrievalCandidateTrace]) -> list[dict[str, Any]]:
        passages: list[dict[str, Any]] = []
        for idx, trace in enumerate(selected, start=1):
            rec = trace.record
            passages.append(
                {
                    "citation_index": idx,
                    "chunk_id": rec.chunk_id,
                    "document_id": rec.document_id,
                    "doc_code": rec.doc_code,
                    "doc_title": rec.doc_title,
                    "doc_status": rec.doc_status,
                    "effective_date": rec.effective_date,
                    "section_heading": rec.section_heading,
                    "page_number": rec.page_number,
                    "char_start": rec.char_start,
                    "char_end": rec.char_end,
                    "text": rec.text,
                    "context_text": rec.context_text,
                    "parent_chunk_id": rec.parent_chunk_id,
                    "has_injection_pattern": rec.has_injection_pattern,
                    "rerank_score": trace.rerank_score,
                    "rrf_score": trace.rrf_score,
                    "bm25_score": trace.bm25_score,
                    "dense_score": trace.dense_score,
                }
            )
        return passages

    def run_query(
        self,
        db: Session,
        question: str,
        retrieval_mode: str | None = None,
        chunking_strategy: str | None = None,
        provider_name: str | None = None,
        model_override: str | None = None,
        top_k: int | None = None,
        top_n: int | None = None,
        persist: bool = True,
    ) -> PipelineExecutionOutput:
        t_start = time.perf_counter()
        mode = retrieval_mode or self.settings.default_retrieval_mode
        strategy = chunking_strategy or self.settings.default_chunking_strategy
        provider_key = provider_name or self.settings.default_generation_provider

        # Validate provider early (enforces cloud opt-in block before any work)
        provider = get_generation_provider(
            settings=self.settings,
            provider_name=provider_key,
            model_override=model_override,
        )

        # Stages 2 & 3: Hybrid Retrieval + Reranking
        retrieval = self.retrieval_engine.retrieve(
            db=db,
            query=question,
            strategy=strategy,
            mode=mode,
            top_k_candidates=top_k or self.settings.retrieval_top_k_candidates,
            top_n=top_n or self.settings.retrieval_top_n_rerank,
        )

        passages = self._passage_dicts(retrieval.selected)

        # Pre-generation abstention check (deterministic low-evidence gate)
        pre_abstain = evaluate_pre_generation_abstention(
            settings=self.settings,
            question=question,
            retrieval=retrieval,
            retrieval_mode=mode,
        )

        # Stage 4a: Indirect Prompt-Injection Scanning & Untrusted XML Wrapping
        # Only raise active injection warnings when retrieved context is actually passed to generation.
        injection_warnings: list[str] = []
        if not pre_abstain.should_abstain:
            for p in passages:
                scan = detect_prompt_injection(str(p["context_text"]))
                if scan.detected or bool(p["has_injection_pattern"]):
                    rules = ", ".join(scan.matched_rules) if scan.matched_rules else "untrusted_directive"
                    injection_warnings.append(
                        f"Neutralized indirect prompt-injection pattern ({rules}) in {p['doc_code']} [{p['chunk_id']}]."
                    )
        injection_detected = len(injection_warnings) > 0

        generate_ms = 0.0
        if pre_abstain.should_abstain:
            model_name = getattr(provider, "model", getattr(provider, "model_name", provider_key))
            structured = StructuredAnswerOutput(
                answer=(
                    "I cannot answer this question reliably because the indexed "
                    f"documents do not contain sufficient supporting evidence. ({pre_abstain.reason})"
                ),
                abstained=True,
                abstention_reason=pre_abstain.reason,
                claims=[],
            )
            gen_result = ProviderGenerationResult(
                structured=structured,
                raw_model_output=json.dumps(structured.model_dump(), indent=2),
                model_name=str(model_name),
                provider_name=provider.provider_name,
            )
        else:
            # Stage 4b: Grounded Structured Generation
            gen_result = provider.generate(
                question=question,
                passages=passages,
                context_xml=build_untrusted_context_xml(passages),
            )
            generate_ms = gen_result.latency_ms

        # Stage 5: Independent Claim-Level Citation Verification
        t_verify = time.perf_counter()
        passage_map = {str(p["chunk_id"]): str(p["context_text"]) for p in passages}
        verification = self.claim_verifier.verify_claims(
            claims=gen_result.structured.claims,
            passage_map=passage_map,
            abstained=gen_result.structured.abstained,
        )
        verify_ms = round((time.perf_counter() - t_verify) * 1000.0, 2)

        post_abstain = evaluate_post_verification_abstention(
            settings=self.settings,
            model_abstained=gen_result.structured.abstained,
            model_reason=gen_result.structured.abstention_reason,
            verification=verification,
            retrieval=retrieval,
        )

        final_abstained = pre_abstain.should_abstain or post_abstain.should_abstain
        final_reason = pre_abstain.reason or post_abstain.reason
        final_answer = gen_result.structured.answer
        if final_abstained and not gen_result.structured.abstained:
            final_answer = (
                "I must abstain from answering this question because independent claim-level "
                f"verification did not confirm sufficient supporting evidence. ({final_reason})"
            )

        total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        latency_breakdown = {
            "embed_ms": retrieval.embed_ms,
            "bm25_ms": retrieval.bm25_ms,
            "dense_ms": retrieval.dense_ms,
            "rrf_ms": retrieval.rrf_ms,
            "rerank_ms": retrieval.rerank_ms,
            "generate_ms": round(generate_ms, 2),
            "verify_ms": verify_ms,
            "total_ms": total_ms,
        }

        query_id = str(uuid.uuid4())
        created_at = datetime.now(UTC)

        # Stage 6: Persist Full Audit Telemetry
        if persist:
            q_log = QueryLog(
                id=query_id,
                question=question,
                retrieval_mode=mode,
                chunking_strategy=strategy,
                provider=gen_result.provider_name,
                model_name=gen_result.model_name,
                answer=final_answer,
                abstained=final_abstained,
                abstention_reason=final_reason,
                groundedness_score=verification.groundedness_score,
                citation_validity_rate=verification.citation_validity_rate,
                injection_detected=injection_detected,
                injection_warnings_json=json.dumps(injection_warnings),
                raw_model_output=gen_result.raw_model_output,
                latency_json=json.dumps(latency_breakdown),
                prompt_tokens=gen_result.prompt_tokens,
                completion_tokens=gen_result.completion_tokens,
                total_tokens=gen_result.total_tokens,
                created_at=created_at,
            )
            db.add(q_log)

            for cand in retrieval.candidates:
                rec = cand.record
                db.add(
                    RetrievalCandidateLog(
                        query_id=query_id,
                        chunk_id=rec.chunk_id,
                        doc_code=rec.doc_code,
                        doc_title=rec.doc_title,
                        section_heading=rec.section_heading,
                        page_number=rec.page_number,
                        bm25_rank=cand.bm25_rank,
                        bm25_score=round(cand.bm25_score, 6),
                        dense_rank=cand.dense_rank,
                        dense_score=round(cand.dense_score, 6),
                        rrf_rank=cand.rrf_rank,
                        rrf_score=round(cand.rrf_score, 6),
                        rerank_rank=cand.rerank_rank,
                        rerank_score=cand.rerank_score,
                        rerank_delta=cand.rerank_delta,
                        selected_for_context=cand.selected_for_context,
                        has_injection_pattern=rec.has_injection_pattern,
                        snippet=rec.text[:320],
                    )
                )

            for vc in verification.claims:
                db.add(
                    ClaimVerificationLog(
                        query_id=query_id,
                        claim_index=vc.claim_index,
                        claim_text=vc.claim_text,
                        cited_chunk_ids_json=json.dumps(vc.cited_chunk_ids),
                        supporting_quote=vc.supporting_quote,
                        status=vc.status,
                        support_score=vc.support_score,
                        quote_match_score=vc.quote_match_score,
                        lexical_overlap_score=vc.lexical_overlap_score,
                        numeric_consistency_score=vc.numeric_consistency_score,
                        nli_entailment_score=vc.nli_entailment_score,
                        explanation=vc.explanation,
                    )
                )

            db.commit()

        return PipelineExecutionOutput(
            query_id=query_id,
            question=question,
            retrieval_mode=mode,
            chunking_strategy=strategy,
            provider=gen_result.provider_name,
            model_name=gen_result.model_name,
            answer=final_answer,
            abstained=final_abstained,
            abstention_reason=final_reason,
            low_evidence_warning=pre_abstain.low_evidence_warning or post_abstain.low_evidence_warning,
            groundedness_score=verification.groundedness_score,
            citation_validity_rate=verification.citation_validity_rate,
            injection_detected=injection_detected,
            injection_warnings=injection_warnings,
            raw_model_output=gen_result.raw_model_output,
            retrieval=retrieval,
            verification=verification,
            latency_ms=latency_breakdown,
            prompt_tokens=gen_result.prompt_tokens,
            completion_tokens=gen_result.completion_tokens,
            total_tokens=gen_result.total_tokens,
            created_at=created_at,
            citation_sources=passages,
        )
