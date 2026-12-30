"""Deterministic Extractive Baseline provider (zero-LLM, offline)."""

from __future__ import annotations

import json
import re
import time
from typing import Any

from app.providers.base import (
    ProviderGenerationResult,
    StructuredAnswerOutput,
    StructuredClaim,
)
from app.retrieval.bm25 import tokenize_technical
from app.security.prompt_guard import strip_injection_sentences

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "for", "of", "in", "to", "and", "or", "what", "which", "how", "does",
    "do", "did", "can", "could", "should", "must", "will", "would", "under",
    "on", "at", "by", "from", "with", "that", "this", "these", "those", "it",
    "its", "their", "they", "them", "we", "our", "you", "your", "if", "when",
    "where", "who", "why", "into", "over", "after", "before", "between", "within",
    "about", "than", "then", "also", "only", "still", "more", "most", "many",
    "much", "per", "any", "all", "both", "each", "other", "such", "as", "not",
    "no", "yes", "helios", "cloud", "systems", "according", "specify", "specified",
    "defined", "describe", "explain", "combine", "compare", "together", "apply",
}

ACTIVE_HINT_RE = re.compile(
    r"\b(?:active|current|currently|latest|now|supersede|effective|v2)\b", re.IGNORECASE
)
DOC_CODE_QUERY_RE = re.compile(r"\b((?:ADR|SPEC|SEC|POL|PM|OPS)-\d{3}(?:-v\d+)?)\b", re.IGNORECASE)
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")


def _content_tokens(text: str) -> set[str]:
    return {t for t in tokenize_technical(text) if t not in STOPWORDS and len(t) > 1}


def _extract_sentences(text: str) -> list[str]:
    cleaned_text, _ = strip_injection_sentences(text)
    # Rejoin soft-wrapped prose without merging paragraphs, headings, rows or list items.
    raw_lines: list[str] = []
    join_next = False
    for raw in cleaned_text.splitlines():
        line = raw.strip()
        if not line:
            join_next = False
            continue
        prose = "|" not in line and not re.match(
            r"^(?:[#>*+=_-]|\d+[.)]\s|[\w ]{1,24}:)", line
        )
        continuation = line[0].islower() or line.startswith(("`", "(", '"'))
        if prose and join_next and continuation and len(raw_lines[-1]) + len(line) < 500:
            raw_lines[-1] += " " + line
        else:
            raw_lines.append(line)
        join_next = prose and not line.endswith((".", "!", "?", ":"))
    sentences: list[str] = []
    last_table_header: str | None = None

    for line in raw_lines:
        # Skip pure visual separators or metadata headers
        if set(line) <= {"=", "-", "_", " "}:
            continue
        if line.startswith("#") or line.upper().startswith("SECTION:"):
            last_table_header = None
            continue
        if re.match(r"^(?:Document ID|Category|Version|Status|Effective Date|Owner|Superseded By)\s*:", line, re.IGNORECASE):
            continue

        # Keep Markdown/TXT table rows clean and compact
        if line.startswith("|") or (" | " in line and line.count("|") >= 2):
            if set(line.replace("|", "").replace("-", "").strip()) == set():
                continue
            # Track header row so data rows stay contextually clear
            if last_table_header is None and not any(ch.isdigit() for ch in line):
                last_table_header = line
                continue
            sentences.append(line)
            continue

        last_table_header = None
        for sent in SENTENCE_SPLIT_RE.split(line):
            s = sent.strip()
            if len(s) >= 24:
                sentences.append(s)
    return sentences


class DeterministicExtractiveProvider:
    """Offline zero-LLM extractive baseline producing exact verbatim citations."""

    provider_name = "extractive"
    model_name = "deterministic-extractive-v2"

    def __init__(self, min_sentence_coverage: float = 0.20) -> None:
        self.min_sentence_coverage = min_sentence_coverage

    def generate(
        self,
        question: str,
        passages: list[dict[str, Any]],
        context_xml: str,
    ) -> ProviderGenerationResult:
        t0 = time.perf_counter()
        q_tokens = _content_tokens(question)
        mentioned_docs = {m.upper() for m in DOC_CODE_QUERY_RE.findall(question)}
        prefers_active = bool(ACTIVE_HINT_RE.search(question))

        if not passages or not q_tokens:
            structured = StructuredAnswerOutput(
                answer="I cannot answer this question because no relevant documentation was retrieved.",
                abstained=True,
                abstention_reason="No supporting passages retrieved.",
                claims=[],
            )
            raw = json.dumps(structured.model_dump(), indent=2)
            return ProviderGenerationResult(
                structured=structured,
                raw_model_output=raw,
                model_name=self.model_name,
                provider_name=self.provider_name,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )

        # When a specific document was requested, don't fill gaps with unrelated specs.
        scoped_docs = mentioned_docs & {str(p["doc_code"]).upper() for p in passages}
        # Score candidate sentences across passages
        scored_sentences: list[tuple[float, float, int, dict[str, Any], str]] = []
        matches: dict[str, set[str]] = {}
        for idx, passage in enumerate(passages, start=1):
            doc_code = str(passage["doc_code"]).upper()
            if scoped_docs and doc_code not in scoped_docs:
                continue
            doc_status = str(passage.get("doc_status", "ACTIVE")).upper()
            passage_text = str(passage["context_text"])
            passage_header_tokens = _content_tokens(
                f"{passage['doc_code']} {passage['doc_title']} {passage['section_heading']}"
            )
            sentences = _extract_sentences(passage_text)

            for sent in sentences:
                s_tokens = _content_tokens(sent)
                if not s_tokens:
                    continue
                # Expand simple English plurals for scoring only. Preserve quoted source text.
                s_tokens.update(
                    term for term in q_tokens
                    if len(term) >= 4 and term.isalpha() and term + "s" in s_tokens
                )
                matches[sent] = q_tokens & s_tokens
                direct_overlap = len(matches[sent]) / len(q_tokens)
                context_overlap = len(q_tokens & (s_tokens | passage_header_tokens)) / len(q_tokens)
                # Weighted relevance favoring direct sentence overlap + section alignment
                score = 0.70 * direct_overlap + 0.30 * context_overlap

                # Prefer rank-1 passage slightly
                score += max(0.0, 0.08 - 0.015 * (idx - 1))

                # Boost if query explicitly cites this doc_code
                if doc_code in mentioned_docs:
                    score += 0.14

                # Temporal policy awareness: prefer ACTIVE over SUPERSEDED
                if doc_status == "ACTIVE" and (prefers_active or doc_code.startswith("POL-")):
                    score += 0.12
                elif doc_status == "SUPERSEDED":
                    score -= 0.25

                # Slight boost for numeric/table rows when question asks quantitative queries
                if any(ch.isdigit() for ch in sent) and re.search(
                    r"\b(?:how many|how long|how often|what is the|what are the|port|sla|rate|limit|timeout|credit|vram|ttl|days|hours|minutes|seconds|ms|%)\b",
                    question,
                    re.IGNORECASE,
                ):
                    score += 0.07

                scored_sentences.append((score, direct_overlap, idx, passage, sent))

        scored_sentences.sort(key=lambda item: (-item[0], item[2]))

        # Check whether top extracted sentence actually covers enough of the query
        if not scored_sentences:
            abstain = True
            best_direct = 0.0
            best_score = 0.0
        else:
            best_score = scored_sentences[0][0]
            best_direct = max(item[1] for item in scored_sentences[:5])
            abstain = best_direct < self.min_sentence_coverage and best_score < 0.34

        if abstain:
            structured = StructuredAnswerOutput(
                answer=(
                    "I must abstain from answering this question because the retrieved "
                    "documents do not contain direct supporting evidence for the requested topic."
                ),
                abstained=True,
                abstention_reason=(
                    f"Extractive evidence coverage below threshold "
                    f"(best_overlap={best_direct:.2f}, score={best_score:.2f})."
                ),
                claims=[],
            )
            raw = json.dumps(structured.model_dump(), indent=2)
            return ProviderGenerationResult(
                structured=structured,
                raw_model_output=raw,
                model_name=self.model_name,
                provider_name=self.provider_name,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )

        # Select up to 3 complementary non-duplicate sentences (encouraging multi-doc synthesis when relevant)
        selected_items: list[tuple[int, dict[str, Any], str]] = []
        seen_norm: set[str] = set()

        # Pass 1: if query mentions multiple docs, grab top sentence from each mentioned doc first
        if len(mentioned_docs) >= 2:
            for target_doc in sorted(mentioned_docs)[:3]:
                for _score, _direct, p_idx, passage, sent in scored_sentences:
                    if str(passage["doc_code"]).upper() == target_doc:
                        norm = sent.lower().strip()
                        if norm not in seen_norm:
                            seen_norm.add(norm)
                            selected_items.append((p_idx, passage, sent))
                            break

        # Pass 2: fill remaining slots (up to 3 total claims)
        # Reward coverage of question terms missing from the claims already selected.
        covered = {term for _, _, text in selected_items for term in matches[text]}
        while len(selected_items) < 3:
            active = any(p["doc_status"] == "ACTIVE" for _, p, _ in selected_items)
            eligible = (
                item for item in scored_sentences
                if item[4].lower().strip() not in seen_norm
                and (not selected_items or item[1] >= 0.16 or item[0] >= 0.35)
                and not (active and item[3].get("doc_status") == "SUPERSEDED")
            )
            best = max(
                eligible,
                key=lambda item: item[0] + len(matches[item[4]] - covered) / len(q_tokens),
                default=None,
            )
            if best is None:
                break
            _, _, p_idx, passage, sent = best
            seen_norm.add(sent.lower().strip())
            selected_items.append((p_idx, passage, sent))
            covered.update(matches[sent])

        claims: list[StructuredClaim] = []
        answer_parts: list[str] = []
        for p_idx, passage, sent in selected_items:
            chunk_id = str(passage["chunk_id"])
            clean_sent = sent.rstrip(".") + "." if not sent.endswith((".", "!", "?", "|")) else sent
            answer_parts.append(f"{clean_sent} [{p_idx}]")
            claims.append(
                StructuredClaim(
                    claim_text=clean_sent,
                    cited_chunk_ids=[chunk_id],
                    supporting_quote=sent[:260],
                )
            )

        structured = StructuredAnswerOutput(
            answer=" ".join(answer_parts),
            abstained=False,
            abstention_reason=None,
            claims=claims,
        )
        raw = json.dumps(structured.model_dump(), indent=2)
        return ProviderGenerationResult(
            structured=structured,
            raw_model_output=raw,
            model_name=self.model_name,
            provider_name=self.provider_name,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
