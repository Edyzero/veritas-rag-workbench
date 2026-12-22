# Retrieval, Reranking & Chunking Design

## Why Hybrid Retrieval?

Pure dense bi-encoder search excels at semantic paraphrase matching (e.g., *"how quickly do we recover from a full data center outage?"* → `ADR-002` RTO/RPO section) but frequently underperforms on exact technical identifiers (`SPEC-007`, `POL-001-v2`, `6432`, `X25519MLKEM768`, `IDEMPOTENCY_PAYLOAD_MISMATCH`). Conversely, BM25 excels on exact error codes, ports, and policy IDs but misses conceptual synonyms.

Veritas combines both signals through a four-stage funnel:

```mermaid
flowchart TD
    Q["Query"] --> BM["Stage 2a: BM25Okapi<br/>Technical tokenizer preserving ADR-001, 12000, ports"]
    Q --> DE["Stage 2b: Dense Bi-Encoder<br/>BAAI/bge-small-en-v1.5 (384-d L2-normalized cosine)"]
    BM -->|"Top-40 sparse"| RRF["Stage 2c: Reciprocal Rank Fusion<br/>RRF(d) = w_b/(k+r_b) + w_d/(k+r_d), k=60"]
    DE -->|"Top-40 dense"| RRF
    RRF -->|"Top-20 fused candidates"| CE["Stage 3: Cross-Encoder Reranker<br/>ms-marco-MiniLM-L-6-v2 full cross-attention"]
    CE -->|"Top-5 high-precision passages"| CTX["Context Window + Rank Delta Telemetry"]
```

## Reciprocal Rank Fusion (RRF)

BM25 scores (unbounded positive floats) and dense cosine similarities (`[-1, 1]`) live on incompatible scales. Naive min-max score blending is brittle to single-query score outliers. Instead, Veritas uses rank-based Reciprocal Rank Fusion:

$$\text{RRF}(d) = \frac{w_{\text{bm25}}}{k + \text{rank}_{\text{bm25}}(d)} + \frac{w_{\text{dense}}}{k + \text{rank}_{\text{dense}}(d)}$$

with $k = 60$ and configurable weights ($w_{\text{bm25}} = 1.0$, $w_{\text{dense}} = 1.0$ by default). Candidates ranked near the top by *both* sparse and dense retrieval receive a strong consensus boost, while single-modality strong matches still enter the top-20 reranking pool.

## Bi-Encoder vs. Cross-Encoder Reranking

- **Bi-Encoder (`BAAI/bge-small-en-v1.5`)**: Encodes queries and chunks independently into 384-dimensional vectors. Fast $O(1)$ query encode + matrix dot-product, but cannot attend token-by-token between query and passage.
- **Cross-Encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2`)**: Concatenates `[CLS] query [SEP] passage [SEP]` and runs full self-attention across query and passage tokens for the top-20 RRF candidates. This dramatically improves precision at rank 1–5, distinguishes `ACTIVE` v2 policies from `SUPERSEDED` v1 policies, and produces calibrated logit scores suitable for our out-of-scope abstention gate.

Every candidate stores `rerank_delta = rrf_rank - rerank_rank` (positive values indicate promotion by the Cross-Encoder), visible live in the **Retrieval Pipeline Debugger**.

## Contextual Metadata Enrichment Without Corrupting Offsets

Every `DocumentChunk` persists exact verbatim character offsets (`char_start`, `char_end`) into `Document.raw_text` so the UI Evidence Drawer highlights exact original passages. At indexing time, Veritas constructs an enriched representation:

```text
[POL-001-v2 | POL-001 (v2.0 — ACTIVE): Data Retention Policy | Status: ACTIVE (Effective: 2025-07-01) | Section: 2. Active Retention Schedule (v2.0)]
<verbatim chunk text>
```

This prevents context-free orphan chunks from losing document identity, version status (`ACTIVE` vs. `SUPERSEDED`), or section headings during dense embedding and cross-encoder scoring.

## Chunking Strategy Tradeoffs

| Strategy | Mechanism | Strengths | Weaknesses |
| :--- | :--- | :--- | :--- |
| `fixed` | 620-char sliding window, 120-char overlap, word-boundary aligned | Uniform token size; simple predictable index size | Can split Markdown/PDF tables mid-row or merge unrelated headings |
| `structural` | Heading-, paragraph-, and table-aware section partitioning (max 1,050 chars) | Preserves full tables and logical section coherence; high numeric/table fidelity | Slightly larger variance in chunk length across dense vs. sparse sections |
| `parent_child` | Small 340-char child chunks for retrieval; expands to full parent section (up to 1,600 chars) at generation time | Sharp dense embedding focus on specific sentences while giving the generator complete surrounding table/policy context | More chunks to embed and store; multiple child hits from the same parent can crowd top-N slots unless deduplicated |
