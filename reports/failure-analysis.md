# Genuine Observed Failure & Hallucination Analysis

Total observed failure cases across both tested providers (180 total frozen item runs): **59**.

## Failure Distribution Summary

| Provider | Failure Type | Observed Count |
| :--- | :--- | ---: |
| `extractive` | `FALSE_ANSWER_ON_UNANSWERABLE` | 1 |
| `extractive` | `LOW_FACT_RECALL` | 23 |
| `extractive` | `OVER_ABSTENTION` | 3 |
| `ollama` | `FALSE_ANSWER_ON_UNANSWERABLE` | 2 |
| `ollama` | `LOW_FACT_RECALL` | 11 |
| `ollama` | `OVER_ABSTENTION` | 14 |
| `ollama` | `PROVIDER_PARSE_OR_TIMEOUT` | 1 |
| `ollama` | `UNSUPPORTED_CLAIM` | 4 |

## Representative Observed Failure Cases (Unedited from `reports/evaluation.json`)

### Failure 1: `eval-029` — `UNSUPPORTED_CLAIM` (`ollama` / `multi_hop_synthesis`)

- **Question**: How do ADR-008 and SPEC-001 combine to bound latency across the Envoy Edge Gateway and downstream RPCs?
- **Gold Docs**: `['ADR-008', 'SPEC-001']` · **Retrieved Top-5 Docs**: `['ADR-008', 'SPEC-001', 'ADR-001', 'ADR-002', 'ADR-004']`
- **Abstained**: `False` (Expected: `False`) · **Groundedness**: `0.67`
- **Gold Reference**: SPEC-001 caps Envoy API Gateway overhead at 18 ms p99 and synchronous read endpoints at 145 ms p99 (32 ms p50), while ADR-008 mandates grpc-timeout deadlines defaulting to 3000 ms for internal reads and 10000 ms for idempotent writes.
- **Observed Output**: The Envoy Edge Gateway's latency is bounded by the global API Gateway overhead of 18 ms at p99, while downstream RPCs are subject to a target p50 latency of 32 ms for synchronous read endpoints and a p99 latency budget of 145 ms. This ensures that the overall latency across both components does not exceed these thresholds.
- **Root Cause**: Independent verifier flagged 1 unsupported claim(s) (groundedness=0.67) due to paraphrase drift, ungrounded number, or weak citation binding.
- **Engineering Recommendation**: Enforce a claim-level self-repair retry loop when independent verification detects UNSUPPORTED claims, or constrain generation to quote-anchored claim templates.

### Failure 2: `eval-041` — `UNSUPPORTED_CLAIM` (`ollama` / `table_and_numeric`)

- **Question**: What is the base delay for Retry Attempt 5 (Final) and how long are idempotency responses cached?
- **Gold Docs**: `['SPEC-004']` · **Retrieved Top-5 Docs**: `['SPEC-004', 'PM-004', 'PM-002', 'PM-003', 'SEC-001']`
- **Abstained**: `False` (Expected: `False`) · **Groundedness**: `0.50`
- **Gold Reference**: Retry Attempt 5 has a 3,200 ms base delay (0 - 3,200 ms jittered window), and idempotency responses are cached in PostgreSQL for 24 hours.
- **Observed Output**: The base delay for Retry Attempt 5 (Final) is 3,200ms with a max jittered window of 3,200ms, retryable statuses including 408, 429, 502, 503, and 504 [1]. Idempotency responses are cached in PostgreSQL for 24 hours.
- **Root Cause**: Independent verifier flagged 1 unsupported claim(s) (groundedness=0.50) due to paraphrase drift, ungrounded number, or weak citation binding.
- **Engineering Recommendation**: Enforce a claim-level self-repair retry loop when independent verification detects UNSUPPORTED claims, or constrain generation to quote-anchored claim templates.

### Failure 3: `eval-065` — `FALSE_ANSWER_ON_UNANSWERABLE` (`ollama` / `unanswerable_out_of_scope`)

- **Question**: What is the maximum payload size for the Helios Legacy SOAP XML v1 billing gateway?
- **Gold Docs**: `[]` · **Retrieved Top-5 Docs**: `['SPEC-001', 'SPEC-007', 'ADR-001', 'SPEC-010', 'SPEC-008']`
- **Abstained**: `False` (Expected: `True`) · **Groundedness**: `1.00`
- **Gold Reference**: ABSTAIN: No SOAP XML v1 billing gateway is described in Helios Cloud Systems documentation.
- **Observed Output**: The maximum payload size for the Helios Legacy SOAP XML v1 billing gateway is 2 MB.
- **Root Cause**: Out-of-scope query achieved a borderline lexical/dense similarity match with an unrelated Helios document (shared domain terms like SLA/API/Helios) and bypassed the abstention gate.
- **Engineering Recommendation**: Raise the Cross-Encoder abstention threshold on Dev calibration or add an explicit query-entity-to-passage coverage gate requiring non-brand query nouns to appear in top-3 context.

### Failure 4: `eval-074` — `FALSE_ANSWER_ON_UNANSWERABLE` (`ollama` / `unanswerable_out_of_scope`)

- **Question**: What percentage discount do accredited universities receive on Helios Enterprise subscriptions?
- **Gold Docs**: `[]` · **Retrieved Top-5 Docs**: `['SPEC-001', 'ADR-002', 'SPEC-007', 'ADR-003', 'POL-004-V2']`
- **Abstained**: `False` (Expected: `True`) · **Groundedness**: `0.50`
- **Gold Reference**: ABSTAIN: Academic pricing discounts are not specified in the documentation.
- **Observed Output**: Accredited universities receive a 10% discount on Helios Enterprise subscriptions.
- **Root Cause**: Out-of-scope query achieved a borderline lexical/dense similarity match with an unrelated Helios document (shared domain terms like SLA/API/Helios) and bypassed the abstention gate.
- **Engineering Recommendation**: Raise the Cross-Encoder abstention threshold on Dev calibration or add an explicit query-entity-to-passage coverage gate requiring non-brand query nouns to appear in top-3 context.

### Failure 5: `eval-071` — `FALSE_ANSWER_ON_UNANSWERABLE` (`extractive` / `unanswerable_out_of_scope`)

- **Question**: What is the SLA uptime credit percentage for the Helios Quantum Annealing Beta tier?
- **Gold Docs**: `[]` · **Retrieved Top-5 Docs**: `['SPEC-001', 'ADR-002', 'SPEC-010', 'SEC-005', 'SPEC-007']`
- **Abstained**: `False` (Expected: `True`) · **Groundedness**: `1.00`
- **Gold Reference**: ABSTAIN: There is no Quantum Annealing Beta tier in the Helios SLA specifications.
- **Observed Output**: Monthly Uptime Percentage is calculated over 5-minute intervals excluding scheduled maintenance. [1] Monthly Uptime Percentage. [1] To sustain Helios Enterprise SLA commitments of 99.99% monthly uptime, the control plane cannot rely on. [2]
- **Root Cause**: Out-of-scope query achieved a borderline lexical/dense similarity match with an unrelated Helios document (shared domain terms like SLA/API/Helios) and bypassed the abstention gate.
- **Engineering Recommendation**: Raise the Cross-Encoder abstention threshold on Dev calibration or add an explicit query-entity-to-passage coverage gate requiring non-brand query nouns to appear in top-3 context.

### Failure 6: `eval-027` — `PROVIDER_PARSE_OR_TIMEOUT` (`ollama` / `multi_hop_synthesis`)

- **Question**: Compare the backup immutability and restore verification controls defined in ADR-009, SEC-007, and OPS-003.
- **Gold Docs**: `['ADR-009', 'SEC-007', 'OPS-003']` · **Retrieved Top-5 Docs**: `[]`
- **Abstained**: `True` (Expected: `False`) · **Groundedness**: `0.00`
- **Gold Reference**: ADR-009 enforces 7-year COMPLIANCE Object Lock immutability on audit buckets, SEC-007 requires clean-room recovery from air-gapped WORM snapshots without paying ransom, and OPS-003 runs nightly automated PostgreSQL/CockroachDB restore verifications within a 45-minute window.
- **Observed Output**: [Provider Error: Ollama generation failed for model 'llama3.2:latest': 1 validation error for StructuredAnswerOutput
claims.0.claim_text
  String should have at least 1 character [type=string_too_short, input_value='', input_type=str]
    For further information visit https://errors.pydantic.dev/2.14/v/string_too_short]
- **Root Cause**: Local model failed structured JSON validation or timed out: Ollama generation failed for model 'llama3.2:latest': 1 validation error for StructuredAnswerOutput
claims.0.claim_text
  String should have at least 1 character [type=string_too_short, input_value='', input_type=str]
    For further information visit https://errors.pydantic.dev/2.14/v/string_too_short
- **Engineering Recommendation**: Use a larger instruction-tuned local model (e.g. deepseek-r1:14b / llama3.1:8b) or add schema repair fallback.

### Failure 7: `eval-011` — `OVER_ABSTENTION` (`ollama` / `single_hop_factual`)

- **Question**: Which signing algorithms are permitted for Helios OAuth 2.1 JWT access tokens, and what happens if a rotated refresh token is replayed?
- **Gold Docs**: `['SPEC-003']` · **Retrieved Top-5 Docs**: `['SPEC-003', 'SEC-002', 'ADR-007', 'SPEC-007', 'ADR-005']`
- **Abstained**: `True` (Expected: `False`) · **Groundedness**: `0.00`
- **Gold Reference**: JWT access tokens are signed exclusively with EdDSA (Ed25519) or ES256 (ECDSA P-256), and replaying an already-rotated refresh token immediately revokes the entire token family.
- **Observed Output**: I must abstain from answering this question because independent claim-level verification did not confirm sufficient supporting evidence. (Abstention enforced by independent claim verifier: 0 of 1 generated claims were supported by cited chunks.)
- **Root Cause**: Valid answerable query triggered abstention due to conservative reranker/coverage threshold or missed supporting chunk in top-N context.
- **Engineering Recommendation**: Expand top-N context for multi-hop queries or apply query decomposition so both supporting documents enter the reranked pool.

### Failure 8: `eval-013` — `OVER_ABSTENTION` (`ollama` / `single_hop_factual`)

- **Question**: At what malformed record ratio does a Bulk Ingestion batch job halt automatically?
- **Gold Docs**: `['SPEC-006']` · **Retrieved Top-5 Docs**: `['SPEC-006', 'SEC-003', 'PM-005', 'ADR-009', 'ADR-002']`
- **Abstained**: `True` (Expected: `False`) · **Groundedness**: `0.00`
- **Gold Reference**: If the malformed record ratio exceeds 5% of a batch, the ingestion job halts automatically with status FAILED_ERROR_THRESHOLD.
- **Observed Output**: I must abstain from answering this question because independent claim-level verification did not confirm sufficient supporting evidence. (Abstention enforced by independent claim verifier: 0 of 1 generated claims were supported by cited chunks.)
- **Root Cause**: Valid answerable query triggered abstention due to conservative reranker/coverage threshold or missed supporting chunk in top-N context.
- **Engineering Recommendation**: Expand top-N context for multi-hop queries or apply query decomposition so both supporting documents enter the reranked pool.

### Failure 9: `eval-026` — `OVER_ABSTENTION` (`extractive` / `multi_hop_synthesis`)

- **Question**: How do ADR-007 and SEC-005 jointly enforce container security from build time through runtime vulnerability remediation?
- **Gold Docs**: `['ADR-007', 'SEC-005']` · **Retrieved Top-5 Docs**: `['ADR-007', 'SEC-005', 'ADR-009', 'SEC-007', 'SEC-008']`
- **Abstained**: `True` (Expected: `False`) · **Groundedness**: `1.00`
- **Gold Reference**: ADR-007 requires distroless images signed with Sigstore Cosign and SPDX 2.3 SBOMs enforced by admission control, while SEC-005 scans images nightly against NVD/KEV with 24-hour KEV remediation and 72-hour Critical CVSS SLAs.
- **Observed Output**: I cannot answer this question reliably because the indexed Helios Cloud Systems documents do not contain sufficient supporting evidence. (Top Cross-Encoder reranker score (-0.84) fell below abstention threshold (-0.50).)
- **Root Cause**: Valid answerable query triggered abstention due to conservative reranker/coverage threshold or missed supporting chunk in top-N context.
- **Engineering Recommendation**: Expand top-N context for multi-hop queries or apply query decomposition so both supporting documents enter the reranked pool.

### Failure 10: `eval-034` — `OVER_ABSTENTION` (`extractive` / `table_and_numeric`)

- **Question**: What are the sustained rate limit, burst cap, and max concurrent streams for the Enterprise API plan tier?
- **Gold Docs**: `['SPEC-001']` · **Retrieved Top-5 Docs**: `['SPEC-001', 'ADR-002', 'SPEC-006', 'SPEC-009', 'PM-001']`
- **Abstained**: `True` (Expected: `False`) · **Groundedness**: `1.00`
- **Gold Reference**: The Enterprise plan tier allows 12,000 req/min sustained, 2,400 req/10s burst cap, 500 concurrent streams, and a 25 MB max payload size.
- **Observed Output**: I must abstain from answering this question because the retrieved Helios Cloud Systems documents do not contain direct supporting evidence for the requested topic.
- **Root Cause**: Valid answerable query triggered abstention due to conservative reranker/coverage threshold or missed supporting chunk in top-N context.
- **Engineering Recommendation**: Expand top-N context for multi-hop queries or apply query decomposition so both supporting documents enter the reranked pool.
