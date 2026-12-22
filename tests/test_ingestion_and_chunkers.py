"""Tests for file ingestion security, magic bytes, limits, path traversal, and all 3 chunkers."""

from __future__ import annotations

import io

import pytest
from app.ingestion.chunkers import build_chunks_for_strategy
from app.ingestion.parser import parse_document_bytes
from app.security.upload import UploadSecurityError, validate_upload_bytes
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


def _make_pdf_bytes(num_pages: int = 1, text: str = "Helios Cloud Systems Specification") -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for page in range(1, num_pages + 1):
        c.drawString(72, 720, f"{text} — Page {page}")
        c.showPage()
    c.save()
    return buf.getvalue()


def test_upload_magic_bytes_and_security_rejections() -> None:
    # Reject fake PDF lacking %PDF- magic header
    with pytest.raises(UploadSecurityError, match="magic bytes"):
        validate_upload_bytes("spec.pdf", b"not actually a pdf file", 1024 * 1024, 50)

    # Reject binary PNG disguised as .txt
    with pytest.raises(UploadSecurityError, match="Binary payload"):
        validate_upload_bytes("notes.txt", b"\x89PNG\r\n\x1a\nfake", 1024 * 1024, 50)

    # Reject invalid UTF-8 markdown
    with pytest.raises(UploadSecurityError, match="UTF-8"):
        validate_upload_bytes("bad.md", b"\xff\xfe\xfd", 1024 * 1024, 50)

    # Reject path traversal
    with pytest.raises(UploadSecurityError, match="Path traversal"):
        validate_upload_bytes("../../etc/passwd.txt", b"hello", 1024 * 1024, 50)

    # Reject unsupported extension
    with pytest.raises(UploadSecurityError, match="Unsupported file extension"):
        validate_upload_bytes("script.exe", b"MZ...", 1024 * 1024, 50)

    # Reject oversized payload
    with pytest.raises(UploadSecurityError, match="exceeds maximum"):
        validate_upload_bytes("huge.txt", b"a" * 2048, max_size_bytes=1024, max_pdf_pages=10)

    # Reject PDF exceeding page cap
    big_pdf = _make_pdf_bytes(num_pages=6)
    with pytest.raises(UploadSecurityError, match="page count"):
        validate_upload_bytes("many.pdf", big_pdf, max_size_bytes=2_000_000, max_pdf_pages=5)

    # Accept valid PDF and generate UUID storage filename
    valid_pdf = _make_pdf_bytes(num_pages=2)
    validated = validate_upload_bytes("ADR-999-test.pdf", valid_pdf, 2_000_000, 10)
    assert validated.file_format == "pdf"
    assert validated.page_count == 2
    assert validated.storage_filename.endswith(".pdf")
    assert validated.storage_filename != "ADR-999-test.pdf"
    assert len(validated.sha256) == 64


def test_all_three_chunking_strategies_preserve_offsets_and_parent_metadata() -> None:
    md_text = (
        "# SPEC-900: Helios Telemetry Quotas\n\n"
        "- **Document ID**: `SPEC-900`\n"
        "- **Status**: ACTIVE\n"
        "- **Effective Date**: 2025-09-01\n\n"
        "## 1. Ingestion Limits\n\n"
        + ("Helios enforces 12,000 events per second per partition with strict schema checks. " * 12)
        + "\n\n## 2. Retention Table\n\n"
        "| Tier | Hot Days | Cold Years |\n"
        "| --- | --- | --- |\n"
        "| Enterprise | 30 | 7 |\n"
        "| Growth | 14 | 3 |\n"
    )
    parsed = parse_document_bytes("SPEC-900-quotas.md", md_text.encode("utf-8"), "md")
    assert parsed.doc_code == "SPEC-900"
    assert parsed.status == "ACTIVE"

    fixed_chunks = build_chunks_for_strategy(parsed, "fixed")
    assert len(fixed_chunks) >= 2
    for ch in fixed_chunks:
        assert ch.char_end > ch.char_start
        assert ch.text == parsed.raw_text[ch.char_start : ch.char_end]
        assert ch.token_count > 0

    structural_chunks = build_chunks_for_strategy(parsed, "structural")
    headings = {c.section_heading for c in structural_chunks}
    assert "1. Ingestion Limits" in headings
    assert "2. Retention Table" in headings
    assert any("| Enterprise | 30 | 7 |" in c.text for c in structural_chunks)

    pc_chunks = build_chunks_for_strategy(parsed, "parent_child")
    assert len(pc_chunks) >= len(structural_chunks)
    for ch in pc_chunks:
        assert ch.parent_chunk_id is not None
        assert ch.parent_text is not None
        assert len(ch.parent_text) >= len(ch.text)
