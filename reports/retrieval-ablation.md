# Retrieval & Chunking Ablation Report

- **Generated (UTC)**: `2026-12-21T05:59:25.389310+00:00`
- **Corpus**: 45 Helios Cloud Systems documents (PDF, Markdown, TXT)
- **Frozen Evaluation Set**: 90 items (70 answerable, 20 unanswerable)
- **Frozen Eval SHA-256**: `28b4cb3fc86ff2dc88a6235d47576c64d62ae8a3befe48fc1e2cef2f6cfea37d`
- **Dense Embedder**: `BAAI/bge-small-en-v1.5`
- **Cross-Encoder Reranker**: `cross-encoder/ms-marco-MiniLM-L-6-v2`

## 1. Retrieval Pipeline Ablation (Structural Chunking)

| Retrieval Mode | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | NDCG@10 | p50 ms | p95 ms |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BM25 Only | 83.3% | 99.5% | 100.0% | 100.0% | 97.1% | 97.8% | 13.4 | 15.1 |
| Dense Vector Only | 79.8% | 97.1% | 97.9% | 100.0% | 94.8% | 95.2% | 13.9 | 15.4 |
| Hybrid RRF (k=60) | 86.2% | 100.0% | 100.0% | 100.0% | 98.6% | 98.7% | 12.6 | 14.1 |
| Hybrid RRF + Cross-Encoder | 84.8% | 100.0% | 100.0% | 100.0% | 97.9% | 98.2% | 333.8 | 395.3 |

## 2. Chunking Strategy Ablation (Hybrid RRF + Cross-Encoder Rerank)

| Strategy | Total Chunks | Recall@5 | MRR@10 | NDCG@10 | Claim Faithfulness | p50 ms |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `fixed` | 114 | 100.0% | 99.3% | 99.1% | 100.0% | 491.0 |
| `structural` | 116 | 100.0% | 97.9% | 98.2% | 100.0% | 429.3 |
| `parent_child` | 185 | 100.0% | 97.9% | 98.3% | 100.0% | 283.6 |
