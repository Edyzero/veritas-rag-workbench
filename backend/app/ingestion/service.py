"""Document ingestion and multi-strategy indexing service."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import Document, DocumentChunk
from app.ingestion.chunkers import VALID_CHUNKING_STRATEGIES, build_chunks_for_strategy
from app.ingestion.parser import ParsedDocument, parse_document_bytes
from app.security.prompt_guard import detect_prompt_injection
from app.security.upload import validate_upload_bytes


def ingest_document_bytes(
    db: Session,
    settings: Settings,
    filename: str,
    content: bytes,
    strategies: tuple[str, ...] = VALID_CHUNKING_STRATEGIES,
    persist_to_disk: bool = True,
) -> tuple[Document, bool]:
    """Validate, parse, persist, and chunk an uploaded document across strategies.

    Returns (document, created_new) where created_new=False if an identical SHA-256 already exists.
    """
    validated = validate_upload_bytes(
        filename=filename,
        content=content,
        max_size_bytes=settings.max_upload_bytes,
        max_pdf_pages=settings.max_pdf_pages,
    )

    existing = db.scalar(select(Document).where(Document.sha256 == validated.sha256))
    if existing is not None:
        # Ensure requested strategies exist for existing doc
        existing_strategies = set(
            db.scalars(
                select(DocumentChunk.strategy).where(DocumentChunk.document_id == existing.id).distinct()
            ).all()
        )
        missing = [s for s in strategies if s not in existing_strategies]
        if missing:
            parsed = parse_document_bytes(existing.filename, content, existing.file_format)
            _write_chunks(db, existing, parsed, tuple(missing))
            db.commit()
        return existing, False

    if persist_to_disk:
        upload_dir = settings.resolved_upload_dir()
        (upload_dir / validated.storage_filename).write_bytes(content)

    parsed = parse_document_bytes(
        filename=validated.sanitized_filename,
        content=content,
        file_format=validated.file_format,
    )
    injection_scan = detect_prompt_injection(parsed.raw_text)

    doc = Document(
        id=str(uuid.uuid4()),
        doc_code=parsed.doc_code,
        filename=validated.sanitized_filename,
        storage_filename=validated.storage_filename,
        file_format=validated.file_format,
        title=parsed.title,
        category=parsed.category,
        version=parsed.version,
        status=parsed.status,
        effective_date=parsed.effective_date,
        sha256=validated.sha256,
        size_bytes=validated.size_bytes,
        page_count=parsed.page_count,
        char_count=len(parsed.raw_text),
        has_prompt_injection_flag=injection_scan.detected,
        raw_text=parsed.raw_text,
        metadata_json=json.dumps(parsed.metadata),
    )
    db.add(doc)
    db.flush()

    _write_chunks(db, doc, parsed, strategies)
    db.commit()
    db.refresh(doc)
    return doc, True


def _write_chunks(
    db: Session,
    doc: Document,
    parsed: ParsedDocument,
    strategies: tuple[str, ...],
) -> int:
    total_added = 0
    for strategy in strategies:
        drafts = build_chunks_for_strategy(parsed, strategy)
        for draft in drafts:
            # Make chunk_id collision-proof even if two uploaded docs share a doc_code
            unique_chunk_id = f"{draft.chunk_id}::{doc.id[:6]}"
            db.add(
                DocumentChunk(
                    id=unique_chunk_id,
                    document_id=doc.id,
                    doc_code=doc.doc_code,
                    strategy=strategy,
                    chunk_index=draft.chunk_index,
                    section_heading=draft.section_heading,
                    page_number=draft.page_number,
                    char_start=draft.char_start,
                    char_end=draft.char_end,
                    token_count=draft.token_count,
                    text=draft.text,
                    parent_chunk_id=f"{draft.parent_chunk_id}::{doc.id[:6]}"
                    if draft.parent_chunk_id
                    else None,
                    parent_text=draft.parent_text,
                    has_injection_pattern=draft.has_injection_pattern,
                )
            )
            total_added += 1
    return total_added


def reindex_document_strategy(db: Session, doc: Document, strategy: str) -> int:
    """Rebuild chunks for a single document under a specific chunking strategy."""
    if strategy not in VALID_CHUNKING_STRATEGIES:
        raise ValueError(f"Unsupported chunking strategy: {strategy}")

    db.execute(
        delete(DocumentChunk).where(
            DocumentChunk.document_id == doc.id,
            DocumentChunk.strategy == strategy,
        )
    )
    parsed = parse_document_bytes(doc.filename, doc.raw_text.encode("utf-8"), "txt")
    # Preserve authoritative document metadata
    parsed = ParsedDocument(
        doc_code=doc.doc_code,
        title=doc.title,
        category=doc.category,
        version=doc.version,
        status=doc.status,
        effective_date=doc.effective_date,
        owner=parsed.owner,
        raw_text=doc.raw_text,
        page_count=doc.page_count,
        page_spans=parsed.page_spans,
        sections=parsed.sections,
        metadata=json.loads(doc.metadata_json or "{}"),
    )
    added = _write_chunks(db, doc, parsed, (strategy,))
    db.commit()
    return added


def seed_directory_if_empty(
    db: Session,
    settings: Settings,
    directory: Path,
    strategies: tuple[str, ...] = VALID_CHUNKING_STRATEGIES,
) -> int:
    """Ingest all supported files from `directory` when the database currently has 0 documents."""
    existing_count = db.query(Document).count()
    if existing_count > 0:
        return 0
    if not directory.exists():
        return 0

    ingested = 0
    for file_path in sorted(directory.iterdir()):
        if not file_path.is_file():
            continue
        if file_path.suffix.lower() not in {".pdf", ".md", ".txt"}:
            continue
        ingest_document_bytes(
            db=db,
            settings=settings,
            filename=file_path.name,
            content=file_path.read_bytes(),
            strategies=strategies,
            persist_to_disk=False,
        )
        ingested += 1
    return ingested
