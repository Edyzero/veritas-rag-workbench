"""Independent claim-level citation verifier (quote alignment + lexical + numeric + optional NLI).

Never relies on the generating LLM's self-reported confidence.
Classifies every atomic claim as SUPPORTED, PARTIAL, or UNSUPPORTED.
"""

from __future__ import annotations

import logging
import math
import re
from dataclasses import dataclass
from typing import Any

from app.providers.base import StructuredClaim
from app.retrieval.bm25 import tokenize_technical
from app.security.prompt_guard import strip_injection_sentences

logger = logging.getLogger(__name__)

NUMERIC_TOKEN_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")
WHITESPACE_RE = re.compile(r"\s+")
STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "for", "of", "in", "to", "and", "or", "with", "that", "this", "these",
    "those", "by", "from", "on", "at", "as", "it", "its", "they", "their",
    "must", "should", "can", "may", "under", "within", "using", "via", "also",
    "all", "any", "not", "no", "per", "up", "into", "over", "after", "before",
}


def _normalize_ws(text: str) -> str:
    return WHITESPACE_RE.sub(" ", text).strip().lower()


def _content_words(text: str) -> set[str]:
    return {t for t in tokenize_technical(text) if t not in STOPWORDS and len(t) > 1}


def _extract_numbers(text: str) -> set[str]:
    nums: set[str] = set()
    for m in NUMERIC_TOKEN_RE.findall(text):
        cleaned = m.replace(",", "").rstrip(".")
        nums.add(cleaned)
        if cleaned.endswith("%"):
            nums.add(cleaned[:-1])
    return nums


def _softmax(logits: list[float]) -> list[float]:
    m = max(logits)
    exps = [math.exp(x - m) for x in logits]
    total = sum(exps)
    return [e / total for e in exps] if total > 0 else [0.0 for _ in logits]


class LocalNliScorer:
    """Optional local NLI Cross-Encoder scoring (premise=source_text, hypothesis=claim)."""

    def __init__(self, model_name: str = "cross-encoder/nli-MiniLM2-L6-H768") -> None:
        import torch
        from sentence_transformers import CrossEncoder

        self.model_name = model_name
        device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(
            "Loading NLI claim-verification model",
            extra={"structured_data": {"model": model_name, "device": device}},
        )
        self._model: Any = CrossEncoder(model_name, device=device)
        id2label = getattr(self._model.model.config, "id2label", None) or {
            0: "contradiction",
            1: "entailment",
            2: "neutral",
        }
        self._entail_idx = 1
        self._contra_idx = 0
        for idx, label in id2label.items():
            low = str(label).lower()
            if "entail" in low:
                self._entail_idx = int(idx)
            elif "contra" in low:
                self._contra_idx = int(idx)

    def score_entailment(self, premise: str, hypothesis: str) -> tuple[float, float]:
        """Return (entailment_prob, contradiction_prob)."""
        raw = self._model.predict([(premise[:1500], hypothesis[:500])], show_progress_bar=False)[0]
        logits = [float(x) for x in raw]
        probs = _softmax(logits)
        entail = probs[self._entail_idx] if self._entail_idx < len(probs) else 0.0
        contra = probs[self._contra_idx] if self._contra_idx < len(probs) else 0.0
        return round(entail, 4), round(contra, 4)


@dataclass
class VerifiedClaimResult:
    claim_index: int
    claim_text: str
    cited_chunk_ids: list[str]
    valid_cited_chunk_ids: list[str]
    supporting_quote: str
    status: str  # SUPPORTED | PARTIAL | UNSUPPORTED
    support_score: float
    quote_match_score: float
    lexical_overlap_score: float
    numeric_consistency_score: float
    nli_entailment_score: float | None
    explanation: str


@dataclass
class VerificationSummary:
    claims: list[VerifiedClaimResult]
    groundedness_score: float
    citation_validity_rate: float
    supported_count: int
    partial_count: int
    unsupported_count: int


class IndependentClaimVerifier:
    """Verifies every claim strictly against cited retrieved chunks."""

    def __init__(
        self,
        nli_enabled: bool = False,
        nli_model_name: str = "cross-encoder/nli-MiniLM2-L6-H768",
    ) -> None:
        self.nli_enabled = nli_enabled
        self.nli_model_name = nli_model_name
        self._nli: LocalNliScorer | None = None

    def _get_nli(self) -> LocalNliScorer | None:
        if not self.nli_enabled:
            return None
        if self._nli is None:
            try:
                self._nli = LocalNliScorer(model_name=self.nli_model_name)
            except Exception as exc:
                logger.warning(
                    "Falling back to deterministic claim verifier (NLI load failed)",
                    extra={"structured_data": {"error": str(exc)}},
                )
                self.nli_enabled = False
                return None
        return self._nli

    def verify_claims(
        self,
        claims: list[StructuredClaim],
        passage_map: dict[str, str],
        abstained: bool = False,
    ) -> VerificationSummary:
        if abstained and not claims:
            return VerificationSummary(
                claims=[],
                groundedness_score=1.0,
                citation_validity_rate=1.0,
                supported_count=0,
                partial_count=0,
                unsupported_count=0,
            )

        if not claims:
            return VerificationSummary(
                claims=[],
                groundedness_score=0.0,
                citation_validity_rate=0.0,
                supported_count=0,
                partial_count=0,
                unsupported_count=0,
            )

        total_refs = 0
        valid_refs = 0
        verified_list: list[VerifiedClaimResult] = []
        nli_scorer = self._get_nli()

        for idx, claim in enumerate(claims):
            cited = [c.strip() for c in claim.cited_chunk_ids if c.strip()]
            total_refs += len(cited)
            valid_cited = [c for c in cited if c in passage_map]
            valid_refs += len(valid_cited)

            if not valid_cited:
                verified_list.append(
                    VerifiedClaimResult(
                        claim_index=idx,
                        claim_text=claim.claim_text,
                        cited_chunk_ids=cited,
                        valid_cited_chunk_ids=[],
                        supporting_quote=claim.supporting_quote,
                        status="UNSUPPORTED",
                        support_score=0.0,
                        quote_match_score=0.0,
                        lexical_overlap_score=0.0,
                        numeric_consistency_score=0.0,
                        nli_entailment_score=None,
                        explanation="Claim cites no valid retrieved chunk_id.",
                    )
                )
                continue

            combined_source = "\n".join(
                strip_injection_sentences(passage_map[cid])[0] or passage_map[cid]
                for cid in valid_cited
            )
            norm_source = _normalize_ws(combined_source)

            # 1. Quote alignment score
            quote = claim.supporting_quote.strip()
            quote_score = 0.0
            if quote:
                norm_quote = _normalize_ws(quote)
                if len(norm_quote) >= 12 and norm_quote in norm_source:
                    quote_score = 1.0
                else:
                    q_words = _content_words(quote)
                    s_words = _content_words(combined_source)
                    quote_score = (len(q_words & s_words) / len(q_words)) if q_words else 0.0

            # 2. Lexical content-word alignment score
            claim_words = _content_words(claim.claim_text)
            source_words = _content_words(combined_source)
            lexical_score = (
                len(claim_words & source_words) / len(claim_words) if claim_words else 0.0
            )

            # 3. Numeric consistency check (catches hallucinated numbers/SLAs/ports)
            claim_nums = _extract_numbers(claim.claim_text)
            source_nums = _extract_numbers(combined_source)
            if claim_nums:
                matched_nums = claim_nums & source_nums
                numeric_score = len(matched_nums) / len(claim_nums)
            else:
                numeric_score = 1.0

            # 4. Optional NLI entailment check
            nli_entail: float | None = None
            nli_contra = 0.0
            if nli_scorer is not None:
                nli_entail, nli_contra = nli_scorer.score_entailment(combined_source, claim.claim_text)

            # Composite support score
            if nli_entail is not None:
                support_score = (
                    0.30 * quote_score
                    + 0.30 * lexical_score
                    + 0.15 * numeric_score
                    + 0.25 * nli_entail
                )
            else:
                support_score = (
                    0.35 * quote_score
                    + 0.45 * lexical_score
                    + 0.20 * numeric_score
                )

            # If exact verbatim claim substring is in source, ensure strong support
            norm_claim = _normalize_ws(claim.claim_text.rstrip("."))
            if len(norm_claim) >= 24 and norm_claim in norm_source:
                support_score = max(support_score, 0.94)
                quote_score = max(quote_score, 1.0)
                lexical_score = max(lexical_score, 0.95)

            # Classify SUPPORTED / PARTIAL / UNSUPPORTED
            reasons: list[str] = []
            if claim_nums and numeric_score < 0.5:
                status = "UNSUPPORTED"
                support_score = min(support_score, 0.34)
                missing_nums = sorted(claim_nums - source_nums)
                reasons.append(f"Numeric mismatch: {missing_nums[:4]} not found in cited chunks.")
            elif nli_contra >= 0.65 and quote_score < 0.95:
                status = "UNSUPPORTED"
                support_score = min(support_score, 0.32)
                reasons.append(f"NLI contradiction detected (p={nli_contra:.2f}).")
            elif support_score >= 0.60 and numeric_score >= 0.70 and (lexical_score >= 0.42 or quote_score >= 0.90):
                status = "SUPPORTED"
                reasons.append("Claim aligns with cited evidence and numeric facts.")
            elif support_score >= 0.36 and (lexical_score >= 0.28 or quote_score >= 0.50):
                status = "PARTIAL"
                reasons.append("Partial lexical/quote alignment; inspect cited passage.")
            else:
                status = "UNSUPPORTED"
                reasons.append("Insufficient lexical, quote, or entailment support in cited chunks.")

            verified_list.append(
                VerifiedClaimResult(
                    claim_index=idx,
                    claim_text=claim.claim_text,
                    cited_chunk_ids=cited,
                    valid_cited_chunk_ids=valid_cited,
                    supporting_quote=quote,
                    status=status,
                    support_score=round(float(support_score), 4),
                    quote_match_score=round(float(quote_score), 4),
                    lexical_overlap_score=round(float(lexical_score), 4),
                    numeric_consistency_score=round(float(numeric_score), 4),
                    nli_entailment_score=nli_entail,
                    explanation=" ".join(reasons),
                )
            )

        supported_count = sum(1 for c in verified_list if c.status == "SUPPORTED")
        partial_count = sum(1 for c in verified_list if c.status == "PARTIAL")
        unsupported_count = sum(1 for c in verified_list if c.status == "UNSUPPORTED")

        groundedness = (supported_count + 0.5 * partial_count) / len(verified_list)
        citation_validity = (valid_refs / total_refs) if total_refs > 0 else 0.0

        return VerificationSummary(
            claims=verified_list,
            groundedness_score=round(float(groundedness), 4),
            citation_validity_rate=round(float(citation_validity), 4),
            supported_count=supported_count,
            partial_count=partial_count,
            unsupported_count=unsupported_count,
        )
