"""End-to-end FastAPI endpoint tests, persistence across restart, and CSV formula sanitization."""

from __future__ import annotations

from pathlib import Path

from app.config import Settings
from app.main import create_app
from app.security.csv_safe import neutralize_csv_cell
from fastapi.testclient import TestClient


def test_csv_formula_injection_neutralization() -> None:
    assert neutralize_csv_cell("=CMD|' /C calc'!A0") == "'=CMD|' /C calc'!A0"
    assert neutralize_csv_cell("+1+1") == "'+1+1"
    assert neutralize_csv_cell("-2+3") == "'-2+3"
    assert neutralize_csv_cell("@SUM(A1:A5)") == "'@SUM(A1:A5)"
    assert neutralize_csv_cell("  =HYPERLINK('evil')") == "'  =HYPERLINK('evil')"
    assert neutralize_csv_cell("normal text") == "normal text"


def test_full_api_workflow_upload_debug_compare_history_and_export(client: TestClient) -> None:
    # 1. Health & Providers
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["document_count"] == 12

    providers = client.get("/api/providers")
    assert providers.status_code == 200
    prov_names = {p["provider"] for p in providers.json()["providers"]}
    assert {"extractive", "ollama", "gemini"} <= prov_names

    # 2. Upload new Markdown document and inspect chunks
    new_doc = (
        b"# ADR-777: Helios Quantum-Safe Test Policy\n\n"
        b"- **Document ID**: `ADR-777`\n- **Status**: ACTIVE\n\n"
        b"## 1. Test Rule\n\n"
        b"Helios test pipeline requires 42 seconds cooldown on canary restarts.\n"
    )
    up = client.post(
        "/api/documents/upload",
        files={"file": ("ADR-777-test.md", new_doc, "text/markdown")},
        data={"strategy": "all"},
    )
    assert up.status_code == 201, up.text
    doc_id = up.json()["document"]["id"]

    chunks = client.get(f"/api/documents/{doc_id}/chunks?strategy=parent_child")
    assert chunks.status_code == 200
    assert len(chunks.json()) >= 1
    assert chunks.json()[0]["parent_chunk_id"] is not None

    # 3. Debug & Compare endpoints
    dbg = client.post(
        "/api/query/debug",
        json={
            "question": "What cooldown applies to canary restarts in ADR-777?",
            "retrieval_mode": "hybrid_rerank",
            "chunking_strategy": "structural",
        },
    )
    assert dbg.status_code == 200
    assert dbg.json()["candidates"][0]["doc_code"] == "ADR-777"

    cmp = client.post(
        "/api/query/compare",
        json={
            "question": "What are the Enterprise API rate limits in SPEC-001?",
            "left": {"label": "BM25", "retrieval_mode": "bm25", "chunking_strategy": "fixed", "top_n": 5},
            "right": {"label": "Hybrid", "retrieval_mode": "hybrid_rerank", "chunking_strategy": "structural", "top_n": 5},
        },
    )
    assert cmp.status_code == 200
    assert 0.0 <= cmp.json()["doc_overlap_ratio"] <= 1.0

    # 4. Run query containing spreadsheet formula prefix to verify CSV neutralization
    q = client.post(
        "/api/query",
        json={
            "question": "=HYPERLINK(\"http://evil\") Enterprise API rate limit SPEC-001?",
            "retrieval_mode": "hybrid_rerank",
            "chunking_strategy": "structural",
            "provider": "extractive",
        },
    )
    assert q.status_code == 200
    query_id = q.json()["query_id"]

    # 5. Feedback & Export CSV / JSON
    fb = client.post(f"/api/history/{query_id}/feedback", json={"feedback": "up", "comment": "=SUM(1,2)"})
    assert fb.status_code == 200
    assert fb.json()["user_feedback"] == "up"

    csv_export = client.get("/api/history/export?format=csv")
    assert csv_export.status_code == 200
    assert "'=HYPERLINK" in csv_export.text
    assert "'=SUM(1,2)" in csv_export.text

    json_export = client.get("/api/history/export?format=json")
    assert json_export.status_code == 200
    assert len(json_export.json()) >= 1


def test_persistence_across_app_restart(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parent.parent
    settings = Settings(
        database_url=f"sqlite:///{(tmp_path / 'persist.db').as_posix()}",
        upload_dir=str(tmp_path / "uploads"),
        corpus_auto_seed_dir=str(repo_root / "data" / "samples"),
        embedder_backend="hash",
        reranker_backend="lexical",
        verifier_nli_enabled=False,
    )

    # First lifecycle: run a query
    app1 = create_app(settings_override=settings)
    with TestClient(app1) as c1:
        res = c1.post(
            "/api/query",
            json={
                "question": "What is the Enterprise API sustained rate limit in SPEC-001?",
                "provider": "extractive",
            },
        )
        assert res.status_code == 200
        saved_id = res.json()["query_id"]

    # Second lifecycle: restart app on the exact same DB
    app2 = create_app(settings_override=settings)
    with TestClient(app2) as c2:
        hist = c2.get("/api/history")
        assert hist.status_code == 200
        ids = [item["id"] for item in hist.json()["items"]]
        assert saved_id in ids
