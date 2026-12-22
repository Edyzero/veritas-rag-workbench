# ADR-005: Valkey/Redis Cluster Separation for Session State vs Ephemeral Cache

- **Document ID**: `ADR-005`
- **Category**: adr
- **Version**: 1.3
- **Status**: ACTIVE
- **Effective Date**: 2025-04-09
- **Owner**: Core Systems

## 1. Incident History and Separation Mandate

Co-locating OAuth session tokens with high-churn query caches caused premature session eviction during traffic spikes. Helios separates in-memory workloads into two isolated Valkey 8.0 clusters: `cache-ephemeral` and `state-session`.

## 2. Eviction and Persistence Policies

The `cache-ephemeral` cluster uses `maxmemory-policy allkeys-lfu`, disables AOF persistence, and caps individual key payload size at 256 KB.

The `state-session` cluster uses `maxmemory-policy noeviction` so sessions are never silently dropped, enables AOF `appendfsync everysec`, and triggers a PagerDuty SEV-2 alert when memory utilization crosses 75%.
