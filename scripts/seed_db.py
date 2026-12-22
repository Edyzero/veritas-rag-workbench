"""Seed the database with either the 12-doc sample corpus or full 45-doc generated corpus."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.db.session import DatabaseManager  # noqa: E402
from app.ingestion.service import ingest_document_bytes  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Veritas RAG Workbench database.")
    parser.add_argument(
        "--corpus",
        choices=["samples", "generated"],
        default="samples",
        help="Which corpus folder to ingest (default: samples).",
    )
    args = parser.parse_args()

    settings = get_settings()
    db_manager = DatabaseManager(settings.database_url)
    db_manager.create_all()

    target_dir = ROOT / "data" / args.corpus
    if not target_dir.exists():
        raise SystemExit(f"Corpus directory not found: {target_dir}. Run scripts/generate_corpus.py first.")

    added = 0
    skipped = 0
    with db_manager.session_factory() as db:
        for fp in sorted(target_dir.iterdir()):
            if fp.is_file() and fp.suffix.lower() in {".pdf", ".md", ".txt"}:
                _, created = ingest_document_bytes(
                    db=db,
                    settings=settings,
                    filename=fp.name,
                    content=fp.read_bytes(),
                    persist_to_disk=False,
                )
                if created:
                    added += 1
                else:
                    skipped += 1
    db_manager.dispose()
    print(f"Seeded {args.corpus}: {added} new document(s), {skipped} already present.")


if __name__ == "__main__":
    main()
