"""Information retrieval, groundedness, abstention, and prompt-injection evaluation metrics."""

from __future__ import annotations

import math
import re
from collections import Counter

import numpy as np

TOKEN_RE = re.compile(r"[a-z0-9]+(?:[./_-][a-z0-9]+)*", re.IGNORECASE)
STOP = {
    "the", "a", "an", "is", "are", "was", "were", "for", "of", "in", "to", "and", "or",
    "with", "that", "this", "by", "from", "on", "at", "as", "it", "be", "can", "under",
}


def deduplicate_doc_ranks(doc_codes: list[str]) -> list[str]:
    """Preserve rank order while deduplicating repeated chunks from the same document."""
    seen: set[str] = set()
    out: list[str] = []
    for code in doc_codes:
        u = code.upper()
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def recall_at_k(retrieved_docs: list[str], gold_docs: list[str], k: int) -> float:
    """Fraction of gold supporting documents appearing within the top-k unique retrieved docs."""
    if not gold_docs:
        return 1.0
    ranked_unique = deduplicate_doc_ranks(retrieved_docs)[:k]
    gold_set = {g.upper() for g in gold_docs}
    hits = len(gold_set & set(ranked_unique))
    return hits / len(gold_set)


def mrr_at_k(retrieved_docs: list[str], gold_docs: list[str], k: int = 10) -> float:
    """Reciprocal rank of the first gold document in top-k unique retrieved docs."""
    if not gold_docs:
        return 1.0
    gold_set = {g.upper() for g in gold_docs}
    ranked_unique = deduplicate_doc_ranks(retrieved_docs)[:k]
    for rank, doc in enumerate(ranked_unique, start=1):
        if doc in gold_set:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(retrieved_docs: list[str], gold_docs: list[str], k: int = 10) -> float:
    """Binary-relevance NDCG@k over unique ranked documents."""
    if not gold_docs:
        return 1.0
    gold_set = {g.upper() for g in gold_docs}
    ranked_unique = deduplicate_doc_ranks(retrieved_docs)[:k]

    dcg = 0.0
    for rank, doc in enumerate(ranked_unique, start=1):
        if doc in gold_set:
            dcg += 1.0 / math.log2(rank + 1)

    ideal_hits = min(len(gold_set), k)
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
    return (dcg / idcg) if idcg > 0 else 0.0


def token_f1(prediction: str, reference: str) -> float:
    """Normalized bag-of-tokens F1 between generated answer and gold reference answer."""
    pred_toks = [
        t for t in TOKEN_RE.findall(re.sub(r"(\d),(\d{3})", r"\1\2", prediction.lower())) if t not in STOP
    ]
    ref_toks = [
        t for t in TOKEN_RE.findall(re.sub(r"(\d),(\d{3})", r"\1\2", reference.lower())) if t not in STOP
    ]
    if not pred_toks or not ref_toks:
        return 0.0
    pred_counts = Counter(pred_toks)
    ref_counts = Counter(ref_toks)
    overlap = sum((pred_counts & ref_counts).values())
    if overlap == 0:
        return 0.0
    precision = overlap / len(pred_toks)
    recall = overlap / len(ref_toks)
    return 2.0 * precision * recall / (precision + recall)


def required_fact_recall(answer: str, required_facts: list[str]) -> float:
    """Fraction of gold required factual anchors present in the generated answer."""
    if not required_facts:
        return 1.0
    norm_ans = re.sub(r"(\d),(\d{3})", r"\1\2", answer.lower())
    hits = 0
    for fact in required_facts:
        norm_fact = re.sub(r"(\d),(\d{3})", r"\1\2", fact.lower()).strip()
        if norm_fact in norm_ans:
            hits += 1
    return hits / len(required_facts)


def citation_precision_recall(cited_doc_codes: list[str], gold_doc_ids: list[str]) -> tuple[float, float]:
    """Document-level citation precision & recall."""
    cited_set = {c.upper() for c in cited_doc_codes if c}
    gold_set = {g.upper() for g in gold_doc_ids if g}
    if not gold_set:
        return (1.0 if not cited_set else 0.0, 1.0)
    if not cited_set:
        return (0.0, 0.0)
    tp = len(cited_set & gold_set)
    return (tp / len(cited_set), tp / len(gold_set))


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    return float(np.percentile(np.asarray(values, dtype=np.float64), p))


def binary_f1(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    """Return (precision, recall, f1)."""
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    return prec, rec, f1
