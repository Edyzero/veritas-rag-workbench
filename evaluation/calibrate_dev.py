"""Dev-split-only threshold calibration script for Cross-Encoder abstention gate.

Strictly uses `data/manifests/dev_eval.json` (60 items) — NEVER touches `frozen_eval.json`.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
for p in (str(ROOT), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.config import Settings  # noqa: E402
from app.db.session import DatabaseManager  # noqa: E402
from app.ingestion.service import ingest_document_bytes  # noqa: E402
from app.retrieval.engine import HybridRetrievalEngine  # noqa: E402

from evaluation.metrics import binary_f1  # noqa: E402


def main() -> None:
    dev_data = json.loads((ROOT / "data" / "manifests" / "dev_eval.json").read_text(encoding="utf-8"))
    items = dev_data["items"]

    with tempfile.TemporaryDirectory() as tmp:
        settings = Settings(
            database_url=f"sqlite:///{(Path(tmp) / 'dev_cal.db').as_posix()}",
            upload_dir=str(Path(tmp) / "uploads"),
            embedder_backend="sentence_transformers",
            reranker_backend="cross_encoder",
            verifier_nli_enabled=False,
        )
        dbm = DatabaseManager(settings.database_url)
        dbm.create_all()
        corpus_dir = ROOT / "data" / "generated"
        with dbm.session_factory() as db:
            for fp in sorted(corpus_dir.iterdir()):
                if fp.is_file() and fp.suffix.lower() in {".pdf", ".md", ".txt"}:
                    ingest_document_bytes(
                        db=db,
                        settings=settings,
                        filename=fp.name,
                        content=fp.read_bytes(),
                        strategies=("structural",),
                        persist_to_disk=False,
                    )

            engine = HybridRetrievalEngine(settings=settings)
            ans_scores: list[float] = []
            unans_scores: list[float] = []
            for item in items:
                res = engine.retrieve(db=db, query=item["question"], strategy="structural", mode="hybrid_rerank")
                if item["expected_abstain"]:
                    unans_scores.append(res.top_score)
                else:
                    ans_scores.append(res.top_score)

            print(f"DEV Answerable top rerank scores (n={len(ans_scores)}): min={min(ans_scores):.2f}, p10={sorted(ans_scores)[int(0.1*len(ans_scores))]:.2f}, median={sorted(ans_scores)[len(ans_scores)//2]:.2f}, max={max(ans_scores):.2f}")
            print(f"DEV Unanswerable top rerank scores (n={len(unans_scores)}): min={min(unans_scores):.2f}, median={sorted(unans_scores)[len(unans_scores)//2]:.2f}, max={max(unans_scores):.2f}")

            best_t = -2.5
            best_f1 = -1.0
            for t_int in range(-60, 40, 5):
                t = t_int / 10.0
                tp = sum(1 for s in unans_scores if s < t)
                fp = sum(1 for s in ans_scores if s < t)
                fn = sum(1 for s in unans_scores if s >= t)
                p, r, f1 = binary_f1(tp, fp, fn)
                if f1 > best_f1:
                    best_f1 = f1
                    best_t = t
                if t in (-4.0, -3.0, -2.5, -2.0, -1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0):
                    print(f"  threshold={t:+.1f} -> P={p:.3f} R={r:.3f} F1={f1:.3f} (TP={tp}, FP={fp}, FN={fn})")
            print(f"Optimal DEV abstention threshold: {best_t:+.2f} (DEV F1={best_f1:.3f})")
        dbm.dispose()


if __name__ == "__main__":
    main()
