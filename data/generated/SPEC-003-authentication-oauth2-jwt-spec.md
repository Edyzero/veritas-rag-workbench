# SPEC-003: OAuth 2.1, OIDC, and Short-Lived JWT Token Specification

- **Document ID**: `SPEC-003`
- **Category**: spec
- **Version**: 2.1
- **Status**: ACTIVE
- **Effective Date**: 2025-06-18
- **Owner**: Identity Platform Team

## 1. Token Lifetimes and Signing Algorithms

Helios Identity Service issues asymmetric JWT access tokens signed exclusively with `EdDSA` (Ed25519) or `ES256` (ECDSA P-256). Symmetric HMAC (`HS256`) signing is prohibited for external API tokens.

Access token TTL is strictly 15 minutes (900 seconds). Refresh tokens use rotating single-use opaque handles with a sliding idle expiry of 14 days and an absolute lifetime of 30 days. Replay of an already-rotated refresh token immediately revokes the entire token family.

## 2. JWKS Rotation and Caching

Signing keys rotate automatically every 90 days. Public JWKS endpoints (`/.well-known/jwks.json`) publish the active key, the next pre-staged key, and the previous key for 24 hours post-rotation. Resource servers cache JWKS for at most 15 minutes and trigger out-of-band refresh on unknown `kid` claims capped at 1 refresh per 30 seconds.
