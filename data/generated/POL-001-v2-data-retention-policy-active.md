# POL-001 (v2.0 — ACTIVE): Customer Telemetry and Log Data Retention Policy

- **Document ID**: `POL-001-v2`
- **Category**: policy
- **Version**: 2.0
- **Status**: ACTIVE
- **Effective Date**: 2025-07-01
- **Owner**: Data Governance Council

## 1. Effective Date and Supersession

This Version 2.0 policy took effect on 2025-07-01 and completely supersedes POL-001-v1 (2023-04-01). All engineering teams must enforce the updated shorter retention windows and faster erasure SLAs below.

## 2. Active Retention Schedule (v2.0)

Under active policy POL-001-v2, application debug logs are retained in hot storage for 30 days (reduced from 90 days in v1.0), customer API access logs for 365 days in compressed WORM archives, and deleted tenant database snapshots must be cryptographically purged within 14 calendar days (reduced from 60 days in v1.0).

Customer GDPR Right to Erasure deletion requests must now complete within 7 calendar days (tightened from 30 days in v1.0) with an automated cryptographic erasure certificate emailed to the tenant administrator.

| Data Class | v1.0 Legacy (Superseded) | v2.0 Active (Effective 2025-07-01) |
| --- | --- | --- |
| Application Debug Logs (Hot) | 90 days | 30 days |
| Customer API Access Logs | 180 days | 365 days (WORM) |
| Deleted Tenant Backup Purge | 60 days | 14 calendar days |
| GDPR Erasure SLA | 30 calendar days | 7 calendar days |
