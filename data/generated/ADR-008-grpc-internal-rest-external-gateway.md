# ADR-008: gRPC with Protobuf v3 Internally and REST/OpenAPI 3.1 Externally

- **Document ID**: `ADR-008`
- **Category**: adr
- **Version**: 1.0
- **Status**: ACTIVE
- **Effective Date**: 2024-11-19
- **Owner**: API Architecture Board

## 1. Protocol Strategy

External customer APIs are exposed exclusively over HTTPS/2 and HTTPS/3 as JSON REST APIs documented via OpenAPI 3.1 to maximize SDK interoperability.

Internal microservice RPCs use gRPC over HTTP/2 with Protobuf v3 contracts managed in the central `helios-protos` monorepo and linted with Buf breaking-change checks.

## 2. Gateway Transcoding and Deadlines

Envoy Edge Gateway performs JSON-to-gRPC transcoding and injects mandatory `grpc-timeout` deadlines on every inbound call. Unbounded RPCs without explicit deadlines are rejected with `INVALID_ARGUMENT`.

Default internal RPC deadline is 3000 ms for synchronous reads and 10000 ms for idempotent writes.
