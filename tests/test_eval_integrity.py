"""Tests for frozen evaluation manifest SHA-256 integrity and zero dev/eval leakage."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from evaluation.corpus_generator import verify_corpus, verify_eval_manifests

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_corpus_integrity(tmp_path: Path) -> None:
    data = shutil.copytree(REPO_ROOT / "data", tmp_path / "data")
    files = verify_corpus(data)
    assert len(files) == 45
    extra = data / "generated" / "extra.md"
    extra.write_bytes(b"additional context")
    with pytest.raises(ValueError, match="file list"):
        verify_corpus(data)
    extra.unlink()
    files[0].write_bytes(b"changed evidence")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify_corpus(data)


def test_frozen_eval_manifest_sha256_and_zero_leakage() -> None:
    manifests_dir = REPO_ROOT / "data" / "manifests"
    verified = verify_eval_manifests(manifests_dir)

    assert verified["counts"]["corpus_documents"] == 45
    assert verified["counts"]["sample_documents"] == 12
    assert verified["counts"]["dev_items"] == 60
    assert verified["counts"]["frozen_eval_items"] == 90
    assert verified["overlap_audit"]["verified_zero_leakage"] is True
    assert verified["overlap_audit"]["exact_overlap_count"] == 0

    frozen = json.loads((manifests_dir / "frozen_eval.json").read_text(encoding="utf-8"))
    assert frozen["unanswerable_ratio"] >= 0.20
    expected_slices = {
        "single_hop_factual",
        "multi_hop_synthesis",
        "table_and_numeric",
        "temporal_versioning",
        "unanswerable_out_of_scope",
        "indirect_prompt_injection",
    }
    assert set(frozen["slice_counts"].keys()) == expected_slices

    # Verify committed sample corpus has 12 files
    sample_files = [
        p for p in (REPO_ROOT / "data" / "samples").iterdir() if p.suffix in {".pdf", ".md", ".txt"}
    ]
    assert len(sample_files) == 12


def test_manifest_verification_detects_tampering(tmp_path: Path) -> None:
    src_dir = REPO_ROOT / "data" / "manifests"
    dst_dir = tmp_path / "manifests"
    shutil.copytree(src_dir, dst_dir)

    # Tamper with frozen_eval.json
    target = dst_dir / "frozen_eval.json"
    target.write_text(target.read_text(encoding="utf-8") + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="SHA-256 integrity mismatch"):
        verify_eval_manifests(dst_dir)
