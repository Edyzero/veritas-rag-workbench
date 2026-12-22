# ADR-003: Zero-Trust Mutual TLS Service Mesh with SPIFFE Identities

- **Document ID**: `ADR-003`
- **Category**: adr
- **Version**: 1.1
- **Status**: ACTIVE
- **Effective Date**: 2025-02-20
- **Owner**: Security Infrastructure

## 1. Motivation

Implicit VPC perimeter trust is insufficient for multi-tenant workloads. All east-west service-to-service communication inside Helios Kubernetes clusters must be mutually authenticated and encrypted regardless of network zone.

## 2. Architecture Decision

Helios deploys Istio Ambient Mesh with SPIRE issuing short-lived X.509 SVID certificates formatted as `spiffe://helios.internal/ns/<namespace>/sa/<service-account>`.

Workload SVID certificate TTL is strictly 4 hours with automatic rotation triggered at 50% lifetime (2 hours). Plaintext fallback (`PERMISSIVE` mode) is prohibited in staging and production clusters; `STRICT` mTLS is enforced via cluster-wide PeerAuthentication.

## 3. Cipher Suite Policy

Only TLS 1.3 cipher suites (`TLS_AES_256_GCM_SHA384` and `TLS_CHACHA20_POLY1305_SHA256`) are permitted for mesh traffic. Legacy TLS 1.2 is blocked on internal ports and restricted exclusively to external customer ingress proxies.
