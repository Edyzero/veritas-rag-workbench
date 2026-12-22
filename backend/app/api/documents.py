"""Document ingestion, upload, chunk inspection, reindexing, and deletion endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Document, DocumentChunk
from app.dependencies import AppContainer, get_container, get_db
from app.ingestion.chunkers import VALID_CHUNKING_STRATEGIES
from app.ingestion.service import ingest_document_bytes, reindex_document_strategy
from app.schemas.documents import (
    ChunkResponse,
    DocumentDetail,
    DocumentSummary,
    ReindexRequest,
    ReindexResponse,
    UploadDocumentResponse,
)
from app.security.upload import UploadSecurityError

router = APIRouter(prefix="/documents", tags=["documents"])


def _chunk_counts_for_docs(db: Session, doc_ids: list[str]) -> dict[str, dict[str, int]]:
    if not doc_ids:
        return {}
    rows = db.execute(
        select(DocumentChunk.document_id, DocumentChunk.strategy, func.count(DocumentChunk.id))
        .where(DocumentChunk.document_id.in_(doc_ids))
        .group_by(DocumentChunk.document_id, DocumentChunk.strategy)
    ).all()
    counts: dict[str, dict[str, int]] = {did: {} for did in doc_ids}
    for did, strat, cnt in rows:
        counts.setdefault(str(did), {})[str(strat)] = int(cnt)
    return counts


def _to_doc_summary(doc: Document, counts: dict[str, int]) -> DocumentSummary:
    return DocumentSummary(
        id=doc.id,
        doc_code=doc.doc_code,
        filename=doc.filename,
        file_format=doc.file_format,
        title=doc.title,
        category=doc.category,
        version=doc.version,
        status=doc.status,
        effective_date=doc.effective_date,
        sha256=doc.sha256,
        size_bytes=doc.size_bytes,
        page_count=doc.page_count,
        char_count=doc.char_count,
        has_prompt_injection_flag=doc.has_prompt_injection_flag,
        chunk_counts=counts,
        created_at=doc.created_at,
    )


@router.get("", response_model=list[DocumentSummary])
def list_documents(
    category: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
) -> list[DocumentSummary]:
    stmt = select(Document).order_by(Document.doc_code.asc(), Document.created_at.desc())
    if category:
        stmt = stmt.where(Document.category == category)
    docs = list(db.scalars(stmt).all())
    if search:
        needle = search.lower().strip()
        docs = [
            d
            for d in docs
            if needle in d.doc_code.lower()
            or needle in d.title.lower()
            or needle in d.filename.lower()
        ]
    counts = _chunk_counts_for_docs(db, [d.id for d in docs])
    return [_to_doc_summary(d, counts.get(d.id, {})) for d in docs]


@router.post("/upload", response_model=UploadDocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    strategy: str = Form(default="all"),
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
) -> UploadDocumentResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")

    strategies: tuple[str, ...]
    if strategy == "all":
        strategies = VALID_CHUNKING_STRATEGIES
    elif strategy in VALID_CHUNKING_STRATEGIES:
        strategies = (strategy,)
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid strategy '{strategy}'. Expected all, fixed, structural, or parent_child.",
        )

    content = await file.read()
    try:
        doc, created_new = ingest_document_bytes(
            db=db,
            settings=container.settings,
            filename=file.filename,
            content=content,
            strategies=strategies,
            persist_to_disk=True,
        )
    except UploadSecurityError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    container.retrieval_engine.invalidate()
    counts = _chunk_counts_for_docs(db, [doc.id]).get(doc.id, {})
    return UploadDocumentResponse(
        document=_to_doc_summary(doc, counts),
        created_new=created_new,
        message=(
            f"Ingested '{doc.filename}' and indexed chunks successfully."
            if created_new
            else f"Document '{doc.filename}' already exists (matching SHA-256); ensured requested index strategies."
        ),
    )


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document_detail(
    document_id: str,
    db: Session = Depends(get_db),
) -> DocumentDetail:
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    counts = _chunk_counts_for_docs(db, [doc.id]).get(doc.id, {})
    return DocumentDetail(
        **_to_doc_summary(doc, counts).model_dump(),
        raw_text_preview=doc.raw_text[:4000],
    )


@router.get("/{document_id}/chunks", response_model=list[ChunkResponse])
def get_document_chunks(
    document_id: str,
    strategy: str = Query(default="structural"),
    db: Session = Depends(get_db),
) -> list[ChunkResponse]:
    if strategy not in VALID_CHUNKING_STRATEGIES:
        raise HTTPException(status_code=400, detail=f"Invalid chunking strategy: {strategy}")
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    chunks = db.scalars(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id, DocumentChunk.strategy == strategy)
        .order_by(DocumentChunk.chunk_index.asc())
    ).all()
    return [
        ChunkResponse(
            id=c.id,
            document_id=c.document_id,
            doc_code=c.doc_code,
            strategy=c.strategy,
            chunk_index=c.chunk_index,
            section_heading=c.section_heading,
            page_number=c.page_number,
            char_start=c.char_start,
            char_end=c.char_end,
            token_count=c.token_count,
            text=c.text,
            parent_chunk_id=c.parent_chunk_id,
            parent_text=c.parent_text,
            has_injection_pattern=c.has_injection_pattern,
        )
        for c in chunks
    ]


@router.post("/{document_id}/reindex", response_model=ReindexResponse)
def reindex_document(
    document_id: str,
    payload: ReindexRequest,
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
) -> ReindexResponse:
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    count = reindex_document_strategy(db, doc, payload.strategy)
    container.retrieval_engine.invalidate(payload.strategy)
    return ReindexResponse(document_id=doc.id, strategy=payload.strategy, chunk_count=count)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
) -> None:
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    db.delete(doc)
    db.commit()
    container.retrieval_engine.invalidate()
