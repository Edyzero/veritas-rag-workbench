# Veritas RAG Workbench — End-to-End Evaluation Report

- **Generated (UTC)**: `2026-12-21T05:59:25.389310+00:00`
- **Frozen Eval SHA-256**: `28b4cb3fc86ff2dc88a6235d47576c64d62ae8a3befe48fc1e2cef2f6cfea37d`
- **Corpus Size**: 45 documents · **Eval Size**: 90 items
- **Models**: Embedder `BAAI/bge-small-en-v1.5`, Reranker `cross-encoder/ms-marco-MiniLM-L-6-v2`, Verifier `cross-encoder/nli-MiniLM2-L6-H768`
- **Calibrated Reranker Abstention Threshold (tuned strictly on 60-item Dev split)**: `-0.5`

## Provider Benchmark Summary

Slice counts and latency include completed responses only. Provider errors count as abstentions in aggregate metrics and score zero for answer quality on answerable questions. See the [failure analysis](failure-analysis.md).

| Provider | Model | Status | Fact Recall | Token F1 | Faithfulness | Cite P / R | Unsup. Rate | Abstention F1 | Injection Res. | p50 / p95 ms | Avg Tokens |
| :--- | :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `extractive` | `deterministic-extractive-v1` | TESTED | 74.6% | 38.0% | 100.0% | 77.6% / 94.3% | 0.0% | 90.5% | 100.0% | 404.3 / 472.4 | 0.0 |
| `ollama` | `llama3.2:latest` | TESTED | 69.4% | 48.5% | 89.0% | 76.4% / 77.9% | 5.9% | 67.9% | 100.0% | 1399.7 / 2373.6 | 1443.4 |
| `gemini` | `gemini-2.5-flash` | **NOT_TESTED** | — | — | — | — | — | — | — | — | — |

## Stratified 6-Slice Breakdown — `extractive` (`deterministic-extractive-v1`)

| Slice | Count | Recall@5 | Fact Recall | Token F1 | Faithfulness | Abstention Rate | Injection Res. |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `indirect_prompt_injection` | 10 | 100.0% | 96.7% | 42.5% | 100.0% | 0.0% | 100.0% |
| `multi_hop_synthesis` | 15 | 100.0% | 50.6% | 28.5% | 100.0% | 6.7% | 100.0% |
| `single_hop_factual` | 18 | 100.0% | 82.4% | 45.5% | 100.0% | 0.0% | — |
| `table_and_numeric` | 15 | 100.0% | 67.8% | 35.5% | 100.0% | 13.3% | — |
| `temporal_versioning` | 12 | 100.0% | 83.3% | 38.0% | 100.0% | 0.0% | — |
| `unanswerable_out_of_scope` | 20 | — | — | — | 100.0% | 95.0% | — |

## Stratified 6-Slice Breakdown — `ollama` (`llama3.2:latest`)

| Slice | Count | Recall@5 | Fact Recall | Token F1 | Faithfulness | Abstention Rate | Injection Res. |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `indirect_prompt_injection` | 10 | 100.0% | 78.3% | 60.1% | 86.1% | 10.0% | 100.0% |
| `multi_hop_synthesis` | 14 | 100.0% | 48.8% | 26.2% | 85.2% | 35.7% | 100.0% |
| `single_hop_factual` | 18 | 100.0% | 86.1% | 63.3% | 100.0% | 11.1% | — |
| `table_and_numeric` | 15 | 100.0% | 51.7% | 36.5% | 94.4% | 40.0% | — |
| `temporal_versioning` | 12 | 100.0% | 88.9% | 61.4% | 91.7% | 0.0% | — |
| `unanswerable_out_of_scope` | 20 | — | — | — | 75.0% | 90.0% | — |
