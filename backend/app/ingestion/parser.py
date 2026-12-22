"""Document parsers for PDF, Markdown, and plain-text files with page & section extraction."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pypdf import PdfReader

DOC_CODE_RE = re.compile(r"\b((?:ADR|SPEC|SEC|POL|PM|OPS)-\d{3}(?:-v\d+)?)\b", re.IGNORECASE)
META_FIELD_RE = {
    "doc_code": re.compile(r"(?:\*\*Document ID\*\*|Document ID)\s*:\s*`?([A-Za-z0-9._-]+)`?", re.IGNORECASE),
    "category": re.compile(r"(?:\*\*Category\*\*|Category)\s*:\s*([A-Za-z0-9_-]+)", re.IGNORECASE),
    "version": re.compile(r"(?:\*\*Version\*\*|Version)\s*:\s*([0-9]+(?:\.[0-9]+)*)", re.IGNORECASE),
    "status": re.compile(r"(?:\*\*Status\*\*|Status)\s*:\s*(ACTIVE|SUPERSEDED|DRAFT|DEPRECATED)", re.IGNORECASE),
    "effective_date": re.compile(r"(?:\*\*Effective Date\*\*|Effective Date)\s*:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", re.IGNORECASE),
    "owner": re.compile(r"(?:\*\*Owner\*\*|Owner)\s*:\s*([^\n|]+)", re.IGNORECASE),
    "superseded_by": re.compile(r"(?:\*\*Superseded By\*\*|Superseded By)\s*:\s*`?([A-Za-z0-9._-]+)`?", re.IGNORECASE),
}

MD_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")
TXT_SECTION_RE = re.compile(r"^SECTION:\s*(.+?)\s*$", re.IGNORECASE)
NUM_HEADING_RE = re.compile(r"^(\d+\.\s+[A-Z][^\n]{3,90})$")


@dataclass(frozen=True)
class PageSpan:
    page_number: int
    char_start: int
    char_end: int


@dataclass(frozen=True)
class ParsedSection:
    heading: str
    char_start: int
    char_end: int
    page_number: int
    text: str


@dataclass(frozen=True)
class ParsedDocument:
    doc_code: str
    title: str
    category: str
    version: str
    status: str
    effective_date: str
    owner: str
    raw_text: str
    page_count: int
    page_spans: list[PageSpan]
    sections: list[ParsedSection]
    metadata: dict[str, Any] = field(default_factory=dict)


def _page_for_offset(offset: int, page_spans: list[PageSpan]) -> int:
    for span in page_spans:
        if span.char_start <= offset < span.char_end:
            return span.page_number
    return page_spans[-1].page_number if page_spans else 1


def _extract_pdf_text(content: bytes) -> tuple[str, list[PageSpan]]:
    reader = PdfReader(io.BytesIO(content))
    parts: list[str] = []
    spans: list[PageSpan] = []
    cursor = 0
    for idx, page in enumerate(reader.pages, start=1):
        extracted = (page.extract_text() or "").replace("\r\n", "\n").replace("\r", "\n").strip()
        # Clean common ReportLab/pypdf line breaks while preserving section headings
        cleaned_lines = [line.rstrip() for line in extracted.splitlines()]
        page_text = "\n".join(cleaned_lines).strip()
        if parts:
            parts.append("\n\n")
            cursor += 2
        start = cursor
        parts.append(page_text)
        cursor += len(page_text)
        spans.append(PageSpan(page_number=idx, char_start=start, char_end=max(start + 1, cursor)))
    return "".join(parts), spans


def _extract_metadata(filename: str, raw_text: str, file_format: str) -> dict[str, str]:
    header_window = raw_text[:1800]
    meta: dict[str, str] = {}
    for key, pattern in META_FIELD_RE.items():
        match = pattern.search(header_window)
        if match:
            meta[key] = match.group(1).strip()

    if "doc_code" not in meta:
        fn_match = DOC_CODE_RE.search(filename) or DOC_CODE_RE.search(header_window)
        if fn_match:
            meta["doc_code"] = fn_match.group(1).upper()
        else:
            stem = Path(filename).stem.upper()
            meta["doc_code"] = re.sub(r"[^A-Z0-9-]+", "-", stem)[:32].strip("-") or "DOC"

    # Extract title from first meaningful line
    title = ""
    for line in raw_text.splitlines()[:12]:
        stripped = line.strip()
        if not stripped or set(stripped) <= {"=", "-", "_"}:
            continue
        if stripped.startswith("# "):
            title = stripped[2:].strip()
            break
        if len(stripped) > 6 and not stripped.lower().startswith("document id:"):
            title = stripped
            break
    meta["title"] = title[:500] if title else Path(filename).stem
    meta.setdefault("category", _infer_category(meta["doc_code"]))
    meta.setdefault("version", "1.0")
    meta.setdefault("status", "SUPERSEDED" if "SUPERSEDED" in header_window.upper() and "SUPERSEDES" not in header_window.upper() else "ACTIVE")
    meta.setdefault("effective_date", "")
    meta.setdefault("owner", "Helios Cloud Systems")
    meta["file_format"] = file_format
    return meta


def _infer_category(doc_code: str) -> str:
    upper = doc_code.upper()
    if upper.startswith("ADR-"):
        return "adr"
    if upper.startswith("SPEC-"):
        return "spec"
    if upper.startswith("SEC-"):
        return "security"
    if upper.startswith("POL-"):
        return "policy"
    if upper.startswith("PM-"):
        return "postmortem"
    if upper.startswith("OPS-"):
        return "operations"
    return "uploaded"


def _extract_sections(raw_text: str, page_spans: list[PageSpan]) -> list[ParsedSection]:
    """Identify logical section boundaries across MD, TXT, and PDF extracted text."""
    lines = raw_text.splitlines(keepends=True)
    headings: list[tuple[int, str]] = []
    offset = 0

    for line in lines:
        stripped = line.strip()
        md_m = MD_HEADING_RE.match(stripped)
        txt_m = TXT_SECTION_RE.match(stripped)
        num_m = NUM_HEADING_RE.match(stripped)

        if md_m and len(md_m.group(1)) >= 2:
            headings.append((offset, md_m.group(2).strip()))
        elif txt_m:
            headings.append((offset, txt_m.group(1).strip()))
        elif num_m and not stripped.endswith(".") and len(stripped.split()) <= 14:
            # Avoid matching numbered action items inside paragraphs (e.g. "1. Enforced ...")
            candidate = num_m.group(1).strip()
            if not re.match(r"^\d+\.\s+(?:Enforced|Enabled|Added|Removed)\b", candidate):
                headings.append((offset, candidate))
        offset += len(line)

    if not headings:
        return [
            ParsedSection(
                heading="Document Overview",
                char_start=0,
                char_end=len(raw_text),
                page_number=1,
                text=raw_text.strip(),
            )
        ]

    sections: list[ParsedSection] = []
    first_start = headings[0][0]
    if first_start > 40:
        preamble = raw_text[:first_start].strip()
        if preamble:
            sections.append(
                ParsedSection(
                    heading="Document Metadata & Overview",
                    char_start=0,
                    char_end=first_start,
                    page_number=_page_for_offset(0, page_spans),
                    text=preamble,
                )
            )

    for idx, (start, heading) in enumerate(headings):
        end = headings[idx + 1][0] if idx + 1 < len(headings) else len(raw_text)
        body = raw_text[start:end].strip()
        if body:
            sections.append(
                ParsedSection(
                    heading=heading[:250],
                    char_start=start,
                    char_end=end,
                    page_number=_page_for_offset(start, page_spans),
                    text=body,
                )
            )

    return sections


def parse_document_bytes(filename: str, content: bytes, file_format: str) -> ParsedDocument:
    """Parse PDF, Markdown, or TXT bytes into structured text, pages, metadata, and sections."""
    if file_format == "pdf":
        raw_text, page_spans = _extract_pdf_text(content)
    else:
        raw_text = content.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        page_spans = [PageSpan(page_number=1, char_start=0, char_end=max(1, len(raw_text)))]

    meta = _extract_metadata(filename, raw_text, file_format)
    sections = _extract_sections(raw_text, page_spans)

    return ParsedDocument(
        doc_code=meta["doc_code"],
        title=meta["title"],
        category=meta["category"],
        version=meta["version"],
        status=meta["status"],
        effective_date=meta["effective_date"],
        owner=meta["owner"],
        raw_text=raw_text,
        page_count=len(page_spans),
        page_spans=page_spans,
        sections=sections,
        metadata={k: v for k, v in meta.items() if k not in {"title"}},
    )
