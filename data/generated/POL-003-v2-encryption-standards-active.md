# POL-003 (v2.0 — ACTIVE): Enterprise Encryption & Post-Quantum Readiness Policy

- **Document ID**: `POL-003-v2`
- **Category**: policy
- **Version**: 2.0
- **Status**: ACTIVE
- **Effective Date**: 2025-06-01
- **Owner**: Security Architecture

## 1. Effective Date and Supersession

Effective 2025-06-01, POL-003-v2 supersedes POL-003-v1 and mandates stronger asymmetric algorithms, faster key rotation, and memory-hard password hashing.

## 2. Active Cryptographic Requirements (v2.0)

All internal traffic MUST use TLS 1.3 with ECDSA P-256 or Ed25519 certificates (RSA-2048 is prohibited for new internal certificates). Customer DEKs rotate automatically every 90 days (tightened from 365 days in v1.0).

Password hashing MUST use Argon2id (`memory=64 MiB`, `iterations=3`, `parallelism=4`); bcrypt cost factor 10 from v1.0 is deprecated for new accounts. External TLS ingress enables hybrid post-quantum key exchange (`X25519MLKEM768`).
