# SEC-002: Emergency Cryptographic Key & Signing Secret Compromise Playbook

- **Document ID**: `SEC-002`
- **Category**: security
- **Version**: 2.0
- **Status**: ACTIVE
- **Effective Date**: 2025-05-03
- **Owner**: Cryptography & IAM Security

## 1. Containment Sequence

If an OIDC JWT signing key or Vault intermediate CA key is suspected compromised, execute the two-person rotation script `helios-sec rotate-key --emergency --approver-a <id> --approver-b <id>` immediately.

Emergency rotation removes the compromised `kid` from `/.well-known/jwks.json` within 120 seconds, invalidates all active Valkey session handles, and forces global re-authentication across affected tenants.

## 2. Customer Webhook Secret Revocation

For compromised customer webhook secrets, dual-secret signing window mode is disabled immediately; the leaked secret is revoked instantaneously rather than honoring the standard 24-hour overlap grace period.
