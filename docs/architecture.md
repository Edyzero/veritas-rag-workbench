# Veritas RAG Workbench — System Architecture

## Overview

**Veritas RAG Workbench** is an inspectable, offline-capable Hybrid Retrieval-Augmented Generation (RAG) and Claim-Level Citation Verification platform designed for high-stakes engineering, API/SLA, and security-policy Q&A. Rather than treating RAG as an opaque prompt wrapper, every stage of ingestion, retrieval, reranking, prompt-injection defense, generation, and independent verification emits structured telemetry persisted in SQLite (WAL mode) or PostgreSQL.

## End-to-End 6-Stage Pipeline

```mermaid
flowchart LR
    subgraph S1["Stage 1: Ingestion & Chunking"]
        U["PDF / MD / TXT Upload"] --> V["Magic-Byte, Size, Page & Path-Traversal Guard"]
        V --> P["Parser (Pages, Sections, Tables, Metadata)"]
        P --> C1["fixed"]
        P --> C2["structural"]
        P --> C3["parent_child"]
    end

    subgraph S2["Stage 2: Hybrid Retrieval"]
        Q["User Query"] --> B["BM25Okapi (rank-bm25)"]
        Q --> E["Dense Embedder (BAAI/bge-small-en-v1.5)"]
        E --> D["L2-Normalized Cosine Search"]
        B --> RRF["Reciprocal Rank Fusion (k=60)"]
        D --> RRF
    end

    subgraph S3["Stage 3: Reranking"]
        RRF -->|"Top-20 Candidates"| CE["Cross-Encoder (ms-marco-MiniLM-L-6-v2)"]
        CE -->|"Top-5 Passages + Rank Deltas"| G0["Pre-Generation Abstention Gate"]
    end

    subgraph S4["Stage 4: Defense & Generation"]
        G0 -->|"Sufficient Evidence"| PG["Prompt-Injection Scan & XML Isolation"]
        PG --> GEN["Provider (Extractive / Local Ollama / Opt-In Gemini)"]
        GEN --> JSON["Pydantic v2 Structured JSON"]
    end

    subgraph S5["Stage 5: Independent Verification"]
        JSON --> VER["Claim Verifier (Quote + Lexical + Numeric + NLI)"]
        VER --> ABS["Post-Verification Abstention Policy"]
    end

    subgraph S6["Stage 6: Persistence & UI"]
        ABS --> DB["SQLite WAL / PostgreSQL Telemetry"]
        DB --> UI["React + TypeScript Workbench"]
    end
```

## Key Architectural Invariants

1. **Decoupled Verification**: The claim verifier (`backend/app/verification/verifier.py`) never trusts the generating LLM's self-reported confidence. Every atomic claim is checked independently against the exact retrieved chunk text referenced by `cited_chunk_ids`.
2. **Untrusted Context Isolation**: Retrieved passages are wrapped in `<UNTRUSTED_RETRIEVED_CONTEXT>` XML tags after scanning and stripping indirect prompt-injection directive sentences (`backend/app/security/prompt_guard.py`). Any closing-tag breakout attempt (`</UNTRUSTED_RETRIEVED_CONTEXT>`) is neutralized before prompt construction.
3. **Verbatim vs. Validated Output Separation**: Every query log stores `raw_model_output` verbatim alongside the validated `StructuredAnswerOutput` and independent verification scores, enabling full forensic debugging.
4. **Zero Silent Cloud Egress**: External cloud APIs (`google-genai` / `gemini-2.5-flash`) are disabled at the code boundary unless BOTH `ENABLE_CLOUD_PROVIDERS=true` and `GEMINI_API_KEY` are configured AND the caller explicitly requests `provider="gemini"`.
5. **Dual-Backend Reproducibility**: Production and local evaluation runs use real local neural models (`BAAI/bge-small-en-v1.5`, `cross-encoder/ms-marco-MiniLM-L-6-v2`, `cross-encoder/nli-MiniLM2-L6-H768`), while CI and unit tests can switch to deterministic zero-download backends (`EMBEDDER_BACKEND=hash`, `RERANKER_BACKEND=lexical`) via environment variables without changing pipeline logic.

## Persistence Schema (SQLAlchemy 2.0 + Alembic)

| Table | Purpose |
| :--- | :--- |
| `documents` | Ingested files with SHA-256 hash, UUID disk filename, page count, document version/status (`ACTIVE`/`SUPERSEDED`), and prompt-injection flag |
| `document_chunks` | Strategy-scoped chunks (`fixed`, `structural`, `parent_child`) storing exact `char_start`/`char_end`, `page_number`, `section_heading`, `token_count`, and optional `parent_chunk_id`/`parent_text` |
| `query_logs` | Executed questions, answers, abstention flags, groundedness & citation validity scores, injection warnings, raw model output, latency JSON, token counts, and user thumbs feedback |
| `retrieval_candidate_logs` | Full top-K candidate trace capturing `bm25_rank`, `bm25_score`, `dense_rank`, `dense_score`, `rrf_rank`, `rrf_score`, `rerank_rank`, `rerank_score`, and `rerank_delta` |
| `claim_verification_logs` | Atomic claim verification status (`SUPPORTED`, `PARTIAL`, `UNSUPPORTED`) with quote match, lexical overlap, numeric consistency, and NLI entailment scores |

## Frontend Technical-Operations Architecture

The React 18 + TypeScript + Vite SPA communicates with FastAPI via a typed client (`frontend/src/api/client.ts`) and exposes six purpose-built views:
- **Ask & Grounded Answer Studio (`/`)**: Query workbench, scenario presets, inline clickable `[1]` citation chips opening a Radix Dialog Evidence Drawer, claim verification breakdown, latency bar, and feedback controls.
- **Retrieval Pipeline Debugger (`/debugger`)**: Stage-by-stage BM25 → Dense → RRF → Rerank candidate inspector with Recharts score visualization and side-by-side configuration comparison.
- **Corpus & Chunk Explorer (`/corpus`)**: Validated file uploads, per-strategy re-indexing, document inventory, and exact chunk boundary / parent-child link inspection.
- **Evaluation & Ablation Dashboard (`/evaluation`)**: Live Recharts visualizations and tables loaded directly from `reports/evaluation.json`.
- **Failure & Hallucination Inspector (`/failures`)**: Filterable audit log of genuine observed failures from the frozen benchmark.
- **Query History & Audit Log (`/history`)**: Searchable, paginated telemetry log with formula-safe CSV and JSON exports.
