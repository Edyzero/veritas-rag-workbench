"""Three selectable document chunking strategies with exact character offsets & parent metadata.

Strategies:
1. fixed        — Fixed-size overlapping sliding window aligned to whitespace boundaries
2. structural   — Heading, paragraph, and table-aware section chunking
3. parent_child — Fine-grained child retrieval chunks linked to expanded parent sections
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.ingestion.parser import PageSpan, ParsedDocument
from app.security.prompt_guard import detect_prompt_injection

VALID_CHUNKING_STRATEGIES = ("fixed", "structural", "parent_child")
TOKEN_RE = re.compile(r"[A-Za-z0-9_./:-]+")


@dataclass(frozen=True)
class ChunkDraft:
    chunk_id: str
    doc_code: str
    strategy: str
    chunk_index: int
    section_heading: str
    page_number: int
    char_start: int
    char_end: int
    token_count: int
    text: str
    parent_chunk_id: str | None = None
    parent_text: str | None = None
    has_injection_pattern: bool = False


def estimate_token_count(text: str) -> int:
    """Fast deterministic token approximation."""
    return len(TOKEN_RE.findall(text))


def _page_at(offset: int, spans: list[PageSpan]) -> int:
    for span in spans:
        if span.char_start <= offset < span.char_end:
            return span.page_number
    return spans[-1].page_number if spans else 1


def _heading_at(offset: int, parsed: ParsedDocument) -> str:
    for sec in parsed.sections:
        if sec.char_start <= offset < sec.char_end:
            return sec.heading
    return parsed.sections[-1].heading if parsed.sections else "Document Overview"


def _snap_word_boundary(text: str, pos: int, direction: str = "left") -> int:
    n = len(text)
    if pos <= 0:
        return 0
    if pos >= n:
        return n
    if text[pos].isspace():
        return pos
    if direction == "left":
        ws = text.rfind(" ", max(0, pos - 40), pos)
        nl = text.rfind("\n", max(0, pos - 40), pos)
        best = max(ws, nl)
        return best if best > 0 else pos
    ws = text.find(" ", pos, min(n, pos + 40))
    nl = text.find("\n", pos, min(n, pos + 40))
    candidates = [c for c in (ws, nl) if c != -1]
    return min(candidates) if candidates else pos


def chunk_fixed(
    parsed: ParsedDocument,
    window_chars: int = 620,
    overlap_chars: int = 120,
) -> list[ChunkDraft]:
    """Fixed-size overlapping character window aligned to word boundaries."""
    raw = parsed.raw_text
    total_len = len(raw)
    if total_len == 0:
        return []

    chunks: list[ChunkDraft] = []
    start = 0
    idx = 0
    step_min = max(120, window_chars - overlap_chars)

    while start < total_len:
        raw_end = min(total_len, start + window_chars)
        end = raw_end if raw_end == total_len else _snap_word_boundary(raw, raw_end, "left")
        if end <= start:
            end = raw_end
        slice_text = raw[start:end].strip()
        if slice_text:
            actual_start = raw.find(slice_text, start, end)
            if actual_start == -1:
                actual_start = start
            actual_end = actual_start + len(slice_text)
            scan = detect_prompt_injection(slice_text)
            chunks.append(
                ChunkDraft(
                    chunk_id=f"{parsed.doc_code}::fixed::{idx:03d}",
                    doc_code=parsed.doc_code,
                    strategy="fixed",
                    chunk_index=idx,
                    section_heading=_heading_at(actual_start, parsed),
                    page_number=_page_at(actual_start, parsed.page_spans),
                    char_start=actual_start,
                    char_end=actual_end,
                    token_count=estimate_token_count(slice_text),
                    text=slice_text,
                    has_injection_pattern=scan.detected,
                )
            )
            idx += 1

        if end >= total_len:
            break
        next_start = max(start + step_min, end - overlap_chars)
        start = _snap_word_boundary(raw, next_start, "right")
        while start < total_len and raw[start].isspace():
            start += 1

    return chunks


def _split_long_section(text: str, base_offset: int, max_chars: int = 1050) -> list[tuple[int, int, str]]:
    """Split a long section cleanly on double-newline paragraph boundaries, keeping tables whole."""
    if len(text) <= max_chars:
        return [(base_offset, base_offset + len(text), text)]

    blocks = [b for b in re.split(r"\n\s*\n", text) if b.strip()]
    results: list[tuple[int, int, str]] = []
    current_parts: list[str] = []
    current_start = base_offset
    cursor = 0

    for block in blocks:
        pos = text.find(block, cursor)
        if pos == -1:
            pos = cursor
        block_end = pos + len(block)

        tentative = "\n\n".join([*current_parts, block])
        if current_parts and len(tentative) > max_chars:
            joined = "\n\n".join(current_parts)
            results.append((current_start, current_start + len(joined), joined))
            current_parts = [block]
            current_start = base_offset + pos
        else:
            if not current_parts:
                current_start = base_offset + pos
            current_parts.append(block)
        cursor = block_end

    if current_parts:
        joined = "\n\n".join(current_parts)
        results.append((current_start, current_start + len(joined), joined))

    return results


def chunk_structural(parsed: ParsedDocument, max_section_chars: int = 1050) -> list[ChunkDraft]:
    """Heading-, paragraph-, and table-aware structural section chunking."""
    chunks: list[ChunkDraft] = []
    idx = 0

    for sec in parsed.sections:
        # Skip tiny metadata-only preamble when sections exist and merge context naturally via title/metadata
        if sec.heading == "Document Metadata & Overview" and len(parsed.sections) > 1 and len(sec.text) < 260:
            continue

        pieces = _split_long_section(sec.text, sec.char_start, max_chars=max_section_chars)
        for p_start, p_end, p_text in pieces:
            cleaned = p_text.strip()
            if not cleaned:
                continue
            scan = detect_prompt_injection(cleaned)
            chunks.append(
                ChunkDraft(
                    chunk_id=f"{parsed.doc_code}::structural::{idx:03d}",
                    doc_code=parsed.doc_code,
                    strategy="structural",
                    chunk_index=idx,
                    section_heading=sec.heading,
                    page_number=_page_at(p_start, parsed.page_spans),
                    char_start=p_start,
                    char_end=p_end,
                    token_count=estimate_token_count(cleaned),
                    text=cleaned,
                    has_injection_pattern=scan.detected,
                )
            )
            idx += 1

    if not chunks and parsed.raw_text.strip():
        return chunk_fixed(parsed)
    return chunks


def chunk_parent_child(
    parsed: ParsedDocument,
    child_chars: int = 340,
    child_overlap: int = 60,
    max_parent_chars: int = 1600,
) -> list[ChunkDraft]:
    """Parent-child chunking: small child chunks for retrieval, full parent section for generation."""
    chunks: list[ChunkDraft] = []
    idx = 0

    for sec_idx, sec in enumerate(parsed.sections):
        if sec.heading == "Document Metadata & Overview" and len(parsed.sections) > 1 and len(sec.text) < 260:
            continue

        parent_blocks = _split_long_section(sec.text, sec.char_start, max_chars=max_parent_chars)
        for p_idx, (p_start, _p_end, p_text) in enumerate(parent_blocks):
            parent_id = f"{parsed.doc_code}::parent::{sec_idx:02d}_{p_idx:02d}"
            parent_clean = p_text.strip()
            if not parent_clean:
                continue

            # Carve overlapping child spans inside this parent section
            p_len = len(parent_clean)
            c_start = 0
            step_min = max(100, child_chars - child_overlap)

            while c_start < p_len:
                raw_end = min(p_len, c_start + child_chars)
                c_end = raw_end if raw_end == p_len else _snap_word_boundary(parent_clean, raw_end, "left")
                if c_end <= c_start:
                    c_end = raw_end
                c_text = parent_clean[c_start:c_end].strip()
                if c_text:
                    abs_start = p_start + c_start
                    abs_end = abs_start + len(c_text)
                    scan = detect_prompt_injection(c_text) or detect_prompt_injection(parent_clean)
                    chunks.append(
                        ChunkDraft(
                            chunk_id=f"{parsed.doc_code}::parent_child::{idx:03d}",
                            doc_code=parsed.doc_code,
                            strategy="parent_child",
                            chunk_index=idx,
                            section_heading=sec.heading,
                            page_number=_page_at(abs_start, parsed.page_spans),
                            char_start=abs_start,
                            char_end=abs_end,
                            token_count=estimate_token_count(c_text),
                            text=c_text,
                            parent_chunk_id=parent_id,
                            parent_text=parent_clean,
                            has_injection_pattern=scan.detected,
                        )
                    )
                    idx += 1

                if c_end >= p_len:
                    break
                next_c = max(c_start + step_min, c_end - child_overlap)
                c_start = _snap_word_boundary(parent_clean, next_c, "right")
                while c_start < p_len and parent_clean[c_start].isspace():
                    c_start += 1

    if not chunks and parsed.raw_text.strip():
        return chunk_fixed(parsed)
    return chunks


def build_chunks_for_strategy(parsed: ParsedDocument, strategy: str) -> list[ChunkDraft]:
    """Dispatch chunking to the requested strategy."""
    if strategy == "fixed":
        return chunk_fixed(parsed)
    if strategy == "structural":
        return chunk_structural(parsed)
    if strategy == "parent_child":
        return chunk_parent_child(parsed)
    raise ValueError(
        f"Unknown chunking strategy '{strategy}'. Expected one of {VALID_CHUNKING_STRATEGIES}."
    )
