"""Deterministic abstention & low-evidence policy enforcement."""

from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings
from app.retrieval.bm25 import tokenize_technical
from app.retrieval.engine import RetrievalResult
from app.verification.verifier import VerificationSummary

QUERY_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "for", "of", "in", "to", "and",
    "or", "what", "which", "how", "does", "do", "did", "can", "under", "on", "at",
    "by", "from", "with", "that", "this", "helios", "cloud", "systems", "exact",
    "current", "currently", "active", "policy", "document", "plan", "tier", "per",
}


@dataclass(frozen=True)
class AbstentionDecision:
    should_abstain: bool
    reason: str | None
    low_evidence_warning: bool


def _query_passage_lexical_coverage(question: str, retrieval: RetrievalResult) -> float:
    q_terms = {t for t in tokenize_technical(question) if t not in QUERY_STOPWORDS and len(t) > 1}
    if not q_terms or not retrieval.selected:
        return 0.0
    best_cov = 0.0
    for cand in retrieval.selected[:3]:
        p_terms = set(tokenize_technical(cand.record.indexable_text))
        cov = len(q_terms & p_terms) / len(q_terms)
        best_cov = max(best_cov, cov)
    return best_cov


def evaluate_pre_generation_abstention(
    settings: Settings,
    question: str,
    retrieval: RetrievalResult,
    retrieval_mode: str,
) -> AbstentionDecision:
    """Determine before generation whether retrieved context is too weak to answer safely."""
    if not retrieval.selected:
        return AbstentionDecision(
            should_abstain=True,
            reason="No documents matched the query in the indexed corpus.",
            low_evidence_warning=True,
        )

    lexical_cov = _query_passage_lexical_coverage(question, retrieval)

    if retrieval_mode == "hybrid_rerank":
        if retrieval.used_neural_reranker:
            # Cross-encoder ms-marco logits: clearly out-of-scope queries score deeply negative
            if retrieval.top_score < settings.min_rerank_score_threshold:
                return AbstentionDecision(
                    should_abstain=True,
                    reason=(
                        f"Top Cross-Encoder reranker score ({retrieval.top_score:.2f}) fell below "
                        f"abstention threshold ({settings.min_rerank_score_threshold:.2f})."
                    ),
                    low_evidence_warning=True,
                )
        else:
            if retrieval.top_score < settings.min_lexical_rerank_threshold:
                return AbstentionDecision(
                    should_abstain=True,
                    reason=(
                        f"Top lexical reranker score ({retrieval.top_score:.2f}) fell below "
                        f"abstention threshold ({settings.min_lexical_rerank_threshold:.2f})."
                    ),
                    low_evidence_warning=True,
                )
    elif lexical_cov < 0.22:
        return AbstentionDecision(
            should_abstain=True,
            reason=(
                f"Low term overlap ({lexical_cov:.2f}) between query and top retrieved passages."
            ),
            low_evidence_warning=True,
        )

    return AbstentionDecision(should_abstain=False, reason=None, low_evidence_warning=False)


def evaluate_post_verification_abstention(
    settings: Settings,
    model_abstained: bool,
    model_reason: str | None,
    verification: VerificationSummary,
    retrieval: RetrievalResult,
) -> AbstentionDecision:
    """Enforce deterministic abstention or low-evidence warning after independent claim verification."""
    if model_abstained:
        return AbstentionDecision(
            should_abstain=True,
            reason=model_reason or "Generator abstained due to insufficient supporting evidence.",
            low_evidence_warning=False,
        )

    if verification.claims and verification.supported_count == 0 and verification.partial_count == 0:
        return AbstentionDecision(
            should_abstain=True,
            reason=(
                "Abstention enforced by independent claim verifier: 0 of "
                f"{len(verification.claims)} generated claims were supported by cited chunks."
            ),
            low_evidence_warning=True,
        )

    if verification.groundedness_score < settings.min_groundedness_threshold:
        # Borderline retrieval + low groundedness -> abstain cleanly
        weak_retrieval = (
            retrieval.used_neural_reranker and retrieval.top_score < 0.5
        ) or (not retrieval.used_neural_reranker and retrieval.top_score < 0.35)
        if weak_retrieval:
            return AbstentionDecision(
                should_abstain=True,
                reason=(
                    f"Low verified groundedness ({verification.groundedness_score:.2f} < "
                    f"{settings.min_groundedness_threshold:.2f}) combined with weak retrieval evidence."
                ),
                low_evidence_warning=True,
            )
        return AbstentionDecision(
            should_abstain=False,
            reason=None,
            low_evidence_warning=True,
        )

    return AbstentionDecision(should_abstain=False, reason=None, low_evidence_warning=False)
