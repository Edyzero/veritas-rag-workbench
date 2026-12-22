# SPEC-010: Helios Managed Vector Index Service Parameters and SLA

- **Document ID**: `SPEC-010`
- **Category**: spec
- **Version**: 1.3
- **Status**: ACTIVE
- **Effective Date**: 2025-08-29
- **Owner**: Search & Retrieval Engineering

## 1. Index Parameters and Vector Limits

Helios Vector Search supports cosine, dot-product, and L2 distance metrics over float32 and int8 scalar-quantized vectors up to 4,096 dimensions. Default HNSW construction parameters are `M=16`, `ef_construction=200`, and query-time `ef_search=128`.

Each index shard holds up to 5 million 768-dimensional vectors with guaranteed Recall@10 >= 0.96 relative to exact brute-force k-NN.

## 2. Query Latency and Freshness

Filtered ANN queries up to `top_k=100` target p95 latency <= 42 ms. Upserted vectors become searchable within a maximum freshness SLA of 1.5 seconds (near-real-time segment refresh).
