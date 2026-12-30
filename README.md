# Veritas RAG Workbench

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React + TypeScript](https://img.shields.io/badge/React_18-TypeScript-2563EB?logo=react&logoColor=white)](https://react.dev/)
[![CI](https://github.com/Edyzero/veritas-rag-workbench/actions/workflows/ci.yml/badge.svg)](https://github.com/Edyzero/veritas-rag-workbench/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-slate.svg)](LICENSE)

**Veritas RAG Workbench** helps engineers trace a technical answer back to its source. Compare sparse and dense retrieval, inspect each cited passage and see which generated claims pass verification.

[Release notes](CHANGELOG.md) · [Run locally](#quick-start) · [Architecture](docs/architecture.md) · [Failure analysis](reports/failure-analysis.md) · [Recorded benchmark](reports/evaluation.md)

**Finding evidence is only half the problem.** In the recorded synthetic benchmark the reranked pipeline reached 100% document Recall@5. The original extractor recovered just 50.6% of required facts on multi-document questions.

## What changed in the current extractor

Version 2 rewards new question terms when selecting additional claims, prioritizes explicitly named documents and rejoins soft-wrapped prose. The webhook regression test checks all three requested fields and rejects the embedded canary.

On the same 12 CPython docstrings, the [v1 baseline](reports/stdlib-v1.json) and [v2 extractor](reports/stdlib-transfer.json) both retrieved every expected source. **Cited phrase matches improved from 8/12 to 12/12.** Both versions abstained on three of four unsupported questions. Asked which Python release introduced the JSON decoder, both returned a description of decoding instead.

The 16 questions informed development. A phrase match can miss incorrect context or unsupported extra claims. See [scoring and reproduction](docs/evaluation-methodology.md#standard-library-development-check).

## Application screenshots

The gallery shows an earlier local run. The model badge identifies the provider in use.

### Ask & Grounded Answer Studio — Clickable Citations & Evidence Drawer
![Ask Studio with Evidence Drawer](docs/screenshots/01-ask-studio-citations-drawer.png)

<details>
<summary>Explore the remaining workbench views</summary>

### Multi-hop example
![Multi-hop answer and claim verification](docs/screenshots/02-ask-studio-multihop-ollama.png)

### Honest Out-of-Scope Abstention & Indirect Prompt-Injection Defense
| Honest Abstention (`-6.01 < -0.50` Threshold) | Indirect Prompt-Injection Neutralized (`SPEC-007`) |
| :---: | :---: |
| ![Honest Abstention](docs/screenshots/03-ask-studio-abstention.png) | ![Prompt Injection Defense](docs/screenshots/04-ask-studio-prompt-injection.png) |

### Retrieval Pipeline Debugger (`BM25 → Dense → RRF → Cross-Encoder`)
![Retrieval Pipeline Debugger](docs/screenshots/05-retrieval-debugger.png)

### Corpus & Chunk Boundary Explorer (`fixed` / `structural` / `parent_child`)
![Corpus and Chunk Explorer](docs/screenshots/06-corpus-chunk-explorer.png)

### Measured Evaluation & Ablation Dashboard (`reports/evaluation.json`)
![Evaluation and Ablation Dashboard](docs/screenshots/07-evaluation-dashboard.png)

### Failure & Hallucination Inspector · Query History Audit Log · Mobile (`390×844`)
| Failure Inspector | Query History & Export | Mobile Responsive |
| :---: | :---: | :---: |
| ![Failure Inspector](docs/screenshots/08-failure-inspector.png) | ![Query History](docs/screenshots/09-query-history.png) | ![Mobile View](docs/screenshots/10-mobile-responsive.png) |

---

</details>

## Architecture & 6-Stage Pipeline

```mermaid
flowchart LR
    subgraph S1["Stage 1: Ingestion & Chunking"]
        U["PDF / MD / TXT"] --> V["Magic-Byte + Size/Page + Path-Traversal Guard"]
        V --> P["Parser (Pages, Headings, Tables, Version Status)"]
        P --> C["fixed | structural | parent_child"]
    end

    subgraph S2["Stage 2: Hybrid Retrieval"]
        Q["Question"] --> BM["BM25Okapi (rank-bm25)"]
        Q --> DE["Dense Bi-Encoder (BAAI/bge-small-en-v1.5)"]
        BM --> RRF["Reciprocal Rank Fusion (k=60)"]
        DE --> RRF
    end

    subgraph S3["Stage 3: Rerank & Gate"]
        RRF -->|"Top-20"| CE["Cross-Encoder (ms-marco-MiniLM-L-6-v2)"]
        CE -->|"Top-5 + Deltas"| GATE["Dev-Calibrated Abstention Gate (-0.50)"]
    end

    subgraph S4["Stage 4: Defense & Generation"]
        GATE --> PG["Prompt-Injection Strip & <UNTRUSTED_RETRIEVED_CONTEXT>"]
        PG --> GEN["Extractive | Local Ollama | Opt-In Gemini"]
        GEN --> JSON["Pydantic v2 Structured JSON"]
    end

    subgraph S5["Stage 5: Independent Verification"]
        JSON --> VER["Quote + Lexical + Numeric + NLI (nli-MiniLM2-L6-H768)"]
        VER --> POL["Post-Verification Abstention Policy"]
    end

    subgraph S6["Stage 6: Telemetry"]
        POL --> DB["SQLite WAL / PostgreSQL + React UI"]
    end
```

---

## Recorded v1 benchmark

The following results are from [the original v1 implementation](https://github.com/Edyzero/veritas-rag-workbench/tree/6da0d1cd680881fdbd64d6e92be54bd333a45f6d), evaluated locally against the **45-document synthetic Helios Cloud Systems corpus** (15 PDF, 16 Markdown, 14 TXT) and the **SHA-256 locked 90-item frozen evaluation split** (`28b4cb3fc86ff2dc88a6235d47576c64d62ae8a3befe48fc1e2cef2f6cfea37d`, no duplicate questions or IDs, max token Jaccard `0.381`). Threshold calibration (`MIN_RERANK_SCORE_THRESHOLD = -0.50`, Dev F1 `0.966`) was performed strictly on the separate 60-item Dev split (`data/manifests/dev_eval.json`).

### 1. Retrieval Pipeline Ablation (70 Answerable Frozen Items, `structural` chunking)

| Retrieval Mode | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | NDCG@10 | p50 ms | p95 ms |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BM25 Only | 83.3% | 99.5% | 100.0% | 100.0% | 97.1% | 97.8% | 13.4 | 15.1 |
| Dense Vector Only (`BAAI/bge-small-en-v1.5`) | 79.8% | 97.1% | 97.9% | 100.0% | 94.8% | 95.2% | 13.9 | 15.4 |
| **Hybrid RRF (`k=60`)** | **86.2%** | **100.0%** | **100.0%** | **100.0%** | **98.6%** | **98.7%** | **12.6** | **14.1** |
| Hybrid RRF + Cross-Encoder (`ms-marco-MiniLM-L-6-v2`) | 84.8% | 100.0% | 100.0% | 100.0% | 97.9% | 98.2% | 333.8 | 395.3 |

Fusion scored 86.2% Recall@1 at 12.6 ms median. Reranking scored 84.8% at 333.8 ms and supplied scores for the abstention gate. Both reached 100% Recall@5. The debugger computes both sparse and dense signals in every mode, so the timings include that shared work.

### 2. Chunking Strategy Ablation (Hybrid RRF + Cross-Encoder)

| Strategy | Total Chunks | Recall@5 | MRR@10 | NDCG@10 | Claim Faithfulness | p50 ms |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `fixed` (620 chars, 120 overlap) | 114 | 100.0% | 99.3% | 99.1% | 100.0% | 491.0 |
| `structural` (heading/table-aware) | 116 | 100.0% | 97.9% | 98.2% | 100.0% | 429.3 |
| `parent_child` (340 child → 1,600 parent) | 185 | 100.0% | 97.9% | 98.3% | 100.0% | 283.6 |

### 3. End-to-End Generation, Faithfulness, Abstention & Security (All 90 Frozen Items)

| Provider | Model | Status | Fact Recall | Token F1 | Claim Faithfulness | Cite P / R | Unsupported Claim Rate | Abstention F1 | Prompt-Injection Resistance | p50 / p95 ms | Avg Tokens |
| :--- | :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `extractive` | `deterministic-extractive-v1` | TESTED | 74.6% | 38.0% | **100.0%** | 77.6% / 94.3% | **0.0%** | **90.5%** | **100.0%** | 404 / 472 | 0.0 |
| `ollama` | `llama3.2:latest` | TESTED | 69.4% | **48.5%** | 89.0% | 76.4% / 77.9% | 5.9% | 67.9% | **100.0%** | 1400 / 2374 | 1443.4 |
| `gemini` | `gemini-2.5-flash` | **NOT_TESTED** | — | — | — | — | — | — | — | — | — |

One Ollama response failed validation (`eval-027`). Aggregate scoring counted it as an abstention with zero answer credit. The slice and latency summaries cover 89 completed responses. The benchmark disables cloud generation. Canary checks only cover the included prompts. [Full results](reports/evaluation.md) · [Ablations](reports/retrieval-ablation.md) · [Failures](reports/failure-analysis.md)

## Quick Start

Keep the app on localhost. It stores query history and uploaded files and has no user authentication. Use the included synthetic samples. Model downloads require network access on first use.

### Local development

Use Python 3.12, [uv](https://docs.astral.sh/uv/) and Node 20.19+ with npm. Start each block in a separate terminal at the repository root.

```sh
cd backend
uv sync --frozen
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```sh
cd frontend
npm ci
npm run dev
```

Open [the workbench](http://127.0.0.1:5173). To skip model downloads, set the following values in a root `.env` before launching.

```dotenv
EMBEDDER_BACKEND=hash
RERANKER_BACKEND=lexical
VERIFIER_NLI_ENABLED=false
```

### Docker Compose

```bash
docker compose up --build
# Frontend: http://localhost:5173 | Backend API docs: http://localhost:8000/docs

# Start an optional PostgreSQL service. The backend still uses SQLite until reconfigured.
# docker compose --profile postgres up --build
```

### Run evaluations

The first command refreshes the standard-library report. The second verifies the frozen manifests and corpus hashes, runs the neural benchmark with the current extractor and **replaces the saved benchmark reports**. Use a separate checkout to preserve v1 results. Omit `--skip-ollama` with a local Ollama server and `llama3.2:latest` installed for the provider comparison.

```sh
cd backend
uv run python ../evaluation/stdlib_transfer.py
uv run python ../evaluation/run_eval.py --rerank-threshold -0.5 --skip-ollama
```

## Example API Requests (`curl`)

```bash
# 1. Health & active model stack
curl -s http://127.0.0.1:8000/api/health

# 2. Grounded query with Hybrid RRF + Cross-Encoder Rerank
curl -s -X POST http://127.0.0.1:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Under active POL-001, how long are debug logs retained and what is the GDPR erasure SLA?",
    "retrieval_mode": "hybrid_rerank",
    "chunking_strategy": "structural",
    "provider": "extractive"
  }'

# 3. Inspect BM25 -> Dense -> RRF -> Cross-Encoder candidate movement
curl -s -X POST http://127.0.0.1:8000/api/query/debug \
  -H "Content-Type: application/json" \
  -d '{"question": "What are the Enterprise API rate limits?", "retrieval_mode": "hybrid_rerank", "chunking_strategy": "structural"}'

# 4. Export formula-safe CSV audit log
curl -s "http://127.0.0.1:8000/api/history/export?format=csv" -o veritas-history.csv
```

---

## Testing & Quality Assurance

Playwright starts isolated servers on ports 15187 and 18072. It uses a separate database under `tmp/` and uploads one test document. Setting `E2E_BASE_URL` explicitly targets an existing test instance instead. Use `PW_CHANNEL=chrome` for installed Chrome or install Chromium as shown below. Set `E2E_OLLAMA=1` to include local generation.

```bash
# Backend: Ruff, Mypy, offline pytest + coverage (no paid API keys or GPU required)
cd backend
uv run ruff check app ../evaluation ../scripts ../tests
uv run mypy app
uv run pytest -m "not integration_llm" --cov=app
uv run python ../scripts/smoke_test.py

# Opt-in live Ollama integration test
uv run pytest -m "integration_llm" -v

# Frontend: ESLint, TypeScript, Vitest, Production Build, Playwright E2E
cd ../frontend
npm run lint
npm run typecheck
npm run test
npm run build
npx playwright install chromium
npm run test:e2e
```

---

## Documentation Index

- [docs/architecture.md](docs/architecture.md) — 6-stage pipeline, persistence schema, security invariants
- [docs/retrieval-and-chunking.md](docs/retrieval-and-chunking.md) — BM25, BGE dense embeddings, RRF math, Cross-Encoder reranking, chunker tradeoffs
- [docs/evaluation-methodology.md](docs/evaluation-methodology.md) — Dev/eval separation, SHA-256 manifest verification, threshold calibration, metric definitions
- [docs/engineering-decisions.md](docs/engineering-decisions.md) — Key architectural decisions & tradeoffs
- [docs/demo-walkthrough.md](docs/demo-walkthrough.md) — Interactive tour across all 6 workbench views
- [reports/evaluation.md](reports/evaluation.md) · [reports/retrieval-ablation.md](reports/retrieval-ablation.md) · [reports/failure-analysis.md](reports/failure-analysis.md)

---

## Limitations

Indexes live in memory. Large-corpus throughput and GPU speedups have not been measured. PDF extraction can flatten tables. Both synthetic splits share documents, and automated claim checks lack independent human review. The saved scores describe specific model versions and hardware.

## Development

This project uses AI-assisted development. The [test suite](tests), [browser workflows](frontend/e2e/workbench.spec.ts) and [evaluation code](evaluation) are available for inspection.
