"""Secure file upload validation: magic bytes, size/page caps, path traversal prevention."""

from __future__ import annotations

import hashlib
import io
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".pdf", ".md", ".txt"}
SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


class UploadSecurityError(ValueError):
    """Raised when an uploaded file fails security or format validation."""


@dataclass(frozen=True)
class ValidatedUpload:
    original_filename: str
    sanitized_filename: str
    storage_filename: str
    file_format: str  # "pdf" | "md" | "txt"
    sha256: str
    size_bytes: int
    page_count: int


def sanitize_filename(raw_filename: str) -> str:
    """Prevent path traversal and strip unsafe path characters."""
    if not raw_filename or "\x00" in raw_filename:
        raise UploadSecurityError("Invalid filename.")

    # Reject explicit directory traversal markers before basename stripping
    normalized = raw_filename.replace("\\", "/")
    if ".." in normalized.split("/") or normalized.startswith("/") or ":" in normalized:
        raise UploadSecurityError("Path traversal detected in filename.")

    basename = Path(normalized).name
    cleaned = SAFE_FILENAME_RE.sub("_", basename).strip("._")
    if not cleaned:
        raise UploadSecurityError("Filename contains no valid characters.")
    return cleaned[:180]


def validate_upload_bytes(
    filename: str,
    content: bytes,
    max_size_bytes: int,
    max_pdf_pages: int,
) -> ValidatedUpload:
    """Validate file extension, magic bytes, UTF-8 validity, size cap, and PDF page cap."""
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise UploadSecurityError(
            f"Unsupported file extension '{ext}'. Allowed: .pdf, .md, .txt."
        )

    size_bytes = len(content)
    if size_bytes == 0:
        raise UploadSecurityError("Uploaded file is empty.")
    if size_bytes > max_size_bytes:
        raise UploadSecurityError(
            f"Uploaded file exceeds maximum allowed size ({max_size_bytes // (1024 * 1024)} MB)."
        )

    page_count = 1
    file_format = ext.lstrip(".")

    if file_format == "pdf":
        if not content.startswith(b"%PDF-"):
            raise UploadSecurityError("Invalid PDF signature (missing %PDF- magic bytes).")
        try:
            reader = PdfReader(io.BytesIO(content))
            page_count = len(reader.pages)
        except Exception as exc:
            raise UploadSecurityError(f"Malformed or unreadable PDF document: {exc}") from exc
        if page_count == 0:
            raise UploadSecurityError("PDF contains zero readable pages.")
        if page_count > max_pdf_pages:
            raise UploadSecurityError(
                f"PDF page count ({page_count}) exceeds limit of {max_pdf_pages} pages."
            )
    else:
        # Reject binary files pretending to be .md / .txt
        if b"\x00" in content or content.startswith((b"%PDF-", b"\x89PNG", b"\xff\xd8\xff", b"PK\x03\x04")):
            raise UploadSecurityError(f"Binary payload rejected for text format '.{file_format}'.")
        try:
            content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise UploadSecurityError("Text/Markdown files must be valid UTF-8.") from exc

    digest = hashlib.sha256(content).hexdigest()
    storage_filename = f"{uuid.uuid4().hex}.{file_format}"

    return ValidatedUpload(
        original_filename=filename,
        sanitized_filename=safe_name,
        storage_filename=storage_filename,
        file_format=file_format,
        sha256=digest,
        size_bytes=size_bytes,
        page_count=page_count,
    )
