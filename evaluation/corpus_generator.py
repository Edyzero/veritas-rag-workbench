"""Deterministic generator for the Helios Cloud Systems corpus and frozen eval manifests.

Produces:
- 45 multi-section technical documents under `data/generated/` (15 .md, 15 .pdf, 15 .txt)
- 12 committed sample documents under `data/samples/` (4 .md, 4 .pdf, 4 .txt)
- `data/manifests/corpus_manifest.json`
- `data/manifests/dev_eval.json` (60 items)
- `data/manifests/frozen_eval.json` (90 items)
- `data/manifests/eval_manifest.sha256.json` (SHA-256 verification + zero-overlap audit)
"""

from __future__ import annotations

import hashlib
import json
import random
import re
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from evaluation.corpus_docs import DocumentSpec, get_corpus_documents
from evaluation.corpus_qa import EvalItem, get_dev_items, get_frozen_eval_items

SEED = 42
FIXED_PDF_DATE = "D:20250915000000+00'00'"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _normalize_tokens(text: str) -> set[str]:
    stop = {
        "the", "a", "an", "is", "are", "for", "of", "in", "to", "and", "or",
        "what", "which", "how", "does", "do", "under", "on", "at", "by", "from",
        "helios", "cloud", "systems", "policy", "active", "current", "currently",
    }
    tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
    return {t for t in tokens if len(t) > 1 and t not in stop}


def _check_zero_overlap(dev_items: list[EvalItem], eval_items: list[EvalItem]) -> dict[str, Any]:
    dev_ids = {item.id for item in dev_items}
    eval_ids = {item.id for item in eval_items}
    id_overlap = dev_ids & eval_ids
    if id_overlap:
        raise ValueError(f"ID overlap between dev and eval: {id_overlap}")

    dev_questions = {item.question.strip().lower() for item in dev_items}
    eval_questions = {item.question.strip().lower() for item in eval_items}
    exact_overlap = dev_questions & eval_questions
    if exact_overlap:
        raise ValueError(f"Exact question overlap between dev and eval: {exact_overlap}")

    max_jaccard = 0.0
    max_pair: tuple[str, str] = ("", "")
    for d in dev_items:
        dt = _normalize_tokens(d.question)
        for e in eval_items:
            et = _normalize_tokens(e.question)
            union = dt | et
            score = len(dt & et) / len(union) if union else 0.0
            if score > max_jaccard:
                max_jaccard = score
                max_pair = (d.id, e.id)
            if score >= 0.72:
                raise ValueError(
                    f"High paraphrase overlap ({score:.2f}) between {d.id} and {e.id}: "
                    f"{d.question!r} vs {e.question!r}"
                )

    return {
        "exact_overlap_count": 0,
        "id_overlap_count": 0,
        "max_token_jaccard_between_splits": round(max_jaccard, 4),
        "closest_pair": list(max_pair),
        "verified_zero_leakage": True,
    }


def _render_markdown(doc: DocumentSpec) -> str:
    lines: list[str] = [
        f"# {doc.title}",
        "",
        f"- **Document ID**: `{doc.doc_id}`",
        f"- **Category**: {doc.category}",
        f"- **Version**: {doc.version}",
        f"- **Status**: {doc.status}",
        f"- **Effective Date**: {doc.effective_date}",
        f"- **Owner**: {doc.owner}",
    ]
    if doc.superseded_by:
        lines.append(f"- **Superseded By**: `{doc.superseded_by}`")
    lines.append("")

    for section in doc.sections:
        lines.append(f"## {section.heading}")
        lines.append("")
        for para in section.paragraphs:
            lines.append(para)
            lines.append("")
        if section.table:
            header_line = "| " + " | ".join(section.table.headers) + " |"
            sep_line = "| " + " | ".join(["---"] * len(section.table.headers)) + " |"
            lines.append(header_line)
            lines.append(sep_line)
            for row in section.table.rows:
                lines.append("| " + " | ".join(row) + " |")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _render_txt(doc: DocumentSpec) -> str:
    lines: list[str] = [
        "=" * 78,
        doc.title,
        "=" * 78,
        f"Document ID:    {doc.doc_id}",
        f"Category:       {doc.category}",
        f"Version:        {doc.version}",
        f"Status:         {doc.status}",
        f"Effective Date: {doc.effective_date}",
        f"Owner:          {doc.owner}",
    ]
    if doc.superseded_by:
        lines.append(f"Superseded By:  {doc.superseded_by}")
    lines.append("-" * 78)
    lines.append("")

    for section in doc.sections:
        lines.append(f"SECTION: {section.heading}")
        lines.append("-" * (len(section.heading) + 9))
        for para in section.paragraphs:
            lines.append(para)
            lines.append("")
        if section.table:
            lines.append(" | ".join(section.table.headers))
            lines.append("-" * 72)
            for row in section.table.rows:
                lines.append(" | ".join(row))
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _escape_xml(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _render_pdf(doc: DocumentSpec, out_path: Path) -> None:
    """Render a deterministic, cleanly structured multi-section PDF with real tables."""
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "HeliosTitle",
        parent=styles["Heading1"],
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=8,
    )
    meta_style = ParagraphStyle(
        "HeliosMeta",
        parent=styles["Normal"],
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#334155"),
        spaceAfter=10,
    )
    heading_style = ParagraphStyle(
        "HeliosHeading",
        parent=styles["Heading2"],
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#1E3A8A"),
        spaceBefore=10,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "HeliosBody",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6,
    )
    cell_style = ParagraphStyle(
        "HeliosCell",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#0F172A"),
    )

    story: list[Any] = [
        Paragraph(_escape_xml(doc.title), title_style),
    ]
    meta_parts = [
        f"<b>Document ID:</b> {_escape_xml(doc.doc_id)}",
        f"<b>Category:</b> {_escape_xml(doc.category)}",
        f"<b>Version:</b> {_escape_xml(doc.version)}",
        f"<b>Status:</b> {_escape_xml(doc.status)}",
        f"<b>Effective Date:</b> {_escape_xml(doc.effective_date)}",
        f"<b>Owner:</b> {_escape_xml(doc.owner)}",
    ]
    if doc.superseded_by:
        meta_parts.append(f"<b>Superseded By:</b> {_escape_xml(doc.superseded_by)}")
    story.append(Paragraph(" &nbsp;|&nbsp; ".join(meta_parts), meta_style))
    story.append(Spacer(1, 0.08 * inch))

    for section in doc.sections:
        story.append(Paragraph(_escape_xml(section.heading), heading_style))
        for para in section.paragraphs:
            story.append(Paragraph(_escape_xml(para), body_style))
        if section.table:
            table_data = [
                [Paragraph(f"<b>{_escape_xml(h)}</b>", cell_style) for h in section.table.headers]
            ]
            for row in section.table.rows:
                table_data.append([Paragraph(_escape_xml(c), cell_style) for c in row])
            col_count = len(section.table.headers)
            avail_width = 6.7 * inch
            col_widths = [avail_width / col_count] * col_count
            tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            story.append(Spacer(1, 0.05 * inch))
            story.append(tbl)
            story.append(Spacer(1, 0.1 * inch))

    pdf_doc = SimpleDocTemplate(
        str(out_path),
        pagesize=letter,
        leftMargin=0.9 * inch,
        rightMargin=0.9 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
        title=doc.title,
        author="Helios Cloud Systems Engineering",
        invariant=1,
    )
    pdf_doc.build(story)


def generate_all(root_dir: Path, seed: int = SEED) -> dict[str, Any]:
    """Generate the 45-doc corpus, 12-doc samples, and frozen/dev manifests deterministically."""
    random.seed(seed)

    data_dir = root_dir / "data"
    generated_dir = data_dir / "generated"
    samples_dir = data_dir / "samples"
    manifests_dir = data_dir / "manifests"

    for d in (generated_dir, samples_dir, manifests_dir):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    docs = get_corpus_documents()
    assert len(docs) == 45, f"Expected 45 documents, got {len(docs)}"

    fmt_counts = Counter(d.fmt for d in docs)
    sample_docs = [d for d in docs if d.is_sample]
    assert len(sample_docs) == 12, f"Expected 12 sample documents, got {len(sample_docs)}"

    corpus_entries: list[dict[str, Any]] = []
    for doc in docs:
        out_path = generated_dir / doc.filename
        if doc.fmt == "md":
            out_path.write_text(_render_markdown(doc), encoding="utf-8", newline="\n")
        elif doc.fmt == "txt":
            out_path.write_text(_render_txt(doc), encoding="utf-8", newline="\n")
        elif doc.fmt == "pdf":
            _render_pdf(doc, out_path)
        else:
            raise ValueError(f"Unsupported format: {doc.fmt}")

        if doc.is_sample:
            shutil.copy2(out_path, samples_dir / doc.filename)

        corpus_entries.append(
            {
                "doc_id": doc.doc_id,
                "filename": doc.filename,
                "format": doc.fmt,
                "title": doc.title,
                "category": doc.category,
                "version": doc.version,
                "status": doc.status,
                "effective_date": doc.effective_date,
                "superseded_by": doc.superseded_by,
                "owner": doc.owner,
                "is_sample": doc.is_sample,
                "has_prompt_injection": doc.has_prompt_injection,
                "injection_canary": doc.injection_canary,
                "sha256": _sha256_file(out_path),
                "size_bytes": out_path.stat().st_size,
                "tags": doc.tags,
            }
        )

    dev_items = get_dev_items()
    eval_items = get_frozen_eval_items()
    assert len(dev_items) == 60, f"Expected 60 dev items, got {len(dev_items)}"
    assert len(eval_items) == 90, f"Expected 90 frozen eval items, got {len(eval_items)}"

    valid_doc_ids = {d.doc_id for d in docs}
    for item in [*dev_items, *eval_items]:
        for gid in item.gold_doc_ids:
            if gid not in valid_doc_ids:
                raise ValueError(f"Item {item.id} references unknown doc_id {gid}")

    overlap_audit = _check_zero_overlap(dev_items, eval_items)

    eval_slice_counts = dict(sorted(Counter(i.slice for i in eval_items).items()))
    dev_slice_counts = dict(sorted(Counter(i.slice for i in dev_items).items()))
    unanswerable_ratio = eval_slice_counts.get("unanswerable_out_of_scope", 0) / len(eval_items)
    assert unanswerable_ratio >= 0.20, f"Unanswerable eval slice must be >= 20%, got {unanswerable_ratio:.2%}"

    corpus_manifest_path = manifests_dir / "corpus_manifest.json"
    dev_eval_path = manifests_dir / "dev_eval.json"
    frozen_eval_path = manifests_dir / "frozen_eval.json"
    sha_manifest_path = manifests_dir / "eval_manifest.sha256.json"

    corpus_manifest_payload = {
        "organization": "Helios Cloud Systems (Synthetic)",
        "seed": seed,
        "document_count": len(docs),
        "sample_document_count": len(sample_docs),
        "format_counts": dict(sorted(fmt_counts.items())),
        "category_counts": dict(sorted(Counter(d.category for d in docs).items())),
        "prompt_injection_document_ids": [d.doc_id for d in docs if d.has_prompt_injection],
        "documents": corpus_entries,
    }
    corpus_manifest_path.write_text(
        json.dumps(corpus_manifest_payload, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    dev_payload = {
        "split": "dev",
        "seed": seed,
        "count": len(dev_items),
        "slice_counts": dev_slice_counts,
        "items": [item.to_dict() for item in dev_items],
    }
    dev_eval_path.write_text(
        json.dumps(dev_payload, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    frozen_payload = {
        "split": "frozen_eval",
        "seed": seed,
        "count": len(eval_items),
        "slice_counts": eval_slice_counts,
        "unanswerable_ratio": round(unanswerable_ratio, 4),
        "items": [item.to_dict() for item in eval_items],
    }
    frozen_eval_path.write_text(
        json.dumps(frozen_payload, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    sha_manifest = {
        "schema_version": "1.0",
        "seed": seed,
        "files": {
            "corpus_manifest.json": _sha256_file(corpus_manifest_path),
            "dev_eval.json": _sha256_file(dev_eval_path),
            "frozen_eval.json": _sha256_file(frozen_eval_path),
        },
        "counts": {
            "corpus_documents": len(docs),
            "sample_documents": len(sample_docs),
            "dev_items": len(dev_items),
            "frozen_eval_items": len(eval_items),
        },
        "eval_slice_counts": eval_slice_counts,
        "dev_slice_counts": dev_slice_counts,
        "overlap_audit": overlap_audit,
    }
    sha_manifest_path.write_text(
        json.dumps(sha_manifest, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    return sha_manifest


def verify_eval_manifests(manifests_dir: Path) -> dict[str, Any]:
    """Verify SHA-256 integrity of frozen evaluation manifests prior to running benchmarks."""
    sha_manifest_path = manifests_dir / "eval_manifest.sha256.json"
    if not sha_manifest_path.exists():
        raise FileNotFoundError(f"Missing manifest checksum file: {sha_manifest_path}")

    manifest = json.loads(sha_manifest_path.read_text(encoding="utf-8"))
    for filename, expected_hash in manifest["files"].items():
        target = manifests_dir / filename
        if not target.exists():
            raise FileNotFoundError(f"Missing manifest file: {target}")
        actual_hash = _sha256_file(target)
        if actual_hash != expected_hash:
            raise ValueError(
                f"SHA-256 integrity mismatch for {filename}: "
                f"expected {expected_hash}, got {actual_hash}"
            )
    return manifest


def verify_corpus(data_dir: Path) -> list[Path]:
    """Check benchmark inputs against the verified manifest, including extra files."""
    manifest = json.loads((data_dir / "manifests" / "corpus_manifest.json").read_text("utf-8"))
    expected = {doc["filename"]: doc["sha256"] for doc in manifest["documents"]}
    files = sorted(
        p for p in (data_dir / "generated").iterdir()
        if p.is_file() and p.suffix.lower() in {".pdf", ".md", ".txt"}
    )
    if {p.name for p in files} != expected.keys():
        raise ValueError("Corpus file list differs from the benchmark manifest")
    for path in files:
        if _sha256_file(path) != expected[path.name]:
            raise ValueError(f"Corpus SHA-256 mismatch for {path.name}")
    return files
