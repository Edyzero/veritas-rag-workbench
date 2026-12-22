# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in **Veritas RAG Workbench**, please open a private security advisory on GitHub or contact the maintainer directly. Do not disclose unpatched vulnerabilities publicly.

## Security Architecture Highlights

- **Untrusted Context Isolation**: All retrieved document passages are wrapped in strict `<UNTRUSTED_RETRIEVED_CONTEXT>` XML delimiters with explicit system prompts forbidding execution of document-embedded directives. Indirect prompt-injection patterns are detected and surfaced in both API responses and UI banners.
- **Upload Validation & Path Traversal Protection**: Uploaded files undergo magic-byte validation (`%PDF-` for PDFs, strict UTF-8 validation for `.md`/`.txt`), configurable size and PDF page limits, UUID-based disk naming, and SHA-256 content hashing.
- **Cloud Opt-In Guard**: No query or document content is ever transmitted to external cloud APIs unless `ENABLE_CLOUD_PROVIDERS=true` and an explicit provider key (`GEMINI_API_KEY`) are configured AND the caller explicitly selects that provider.
- **Export Sanitization**: CSV exports neutralize spreadsheet formula-injection prefixes (`=`, `+`, `-`, `@`, `\t`, `\r`).
- **Sanitized Telemetry & Rate Limiting**: Structured JSON logs redact API keys and secrets and omit full raw corpus payloads. Sliding-window per-IP rate limiting protects query and upload endpoints.
