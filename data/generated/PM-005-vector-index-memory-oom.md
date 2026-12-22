# PM-005: Postmortem — Vector Search Shard OOM During Unbounded Bulk Upsert

- **Document ID**: `PM-005`
- **Category**: postmortem
- **Version**: 1.0
- **Status**: ACTIVE
- **Effective Date**: 2025-09-02
- **Owner**: Search & Retrieval Engineering

## 1. Summary and Root Cause

On 2025-08-31, vector shard `vs-prod-04` suffered an OOMKill (128 GB RAM limit) after a tenant submitted 4.2 million float32 3072-dimensional vectors in a single burst while HNSW graph merge compaction ran concurrently, temporarily doubling memory footprint.

## 2. Corrective Controls

1. Enabled int8 scalar quantization by default for indices exceeding 2 million vectors, cutting RAM usage by 71% with < 0.8% Recall@10 degradation. 2. Enforced per-shard write admission backpressure (HTTP 429) whenever heap utilization surpasses 80%.
