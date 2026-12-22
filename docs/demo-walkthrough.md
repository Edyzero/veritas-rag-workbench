# Veritas RAG Workbench — Interactive Demo Walkthrough

Follow this 6-part tour to experience every core capability of **Veritas RAG Workbench**.

## 1. Ask & Grounded Answer Studio (`/`)
1. **Numeric Table Grounding**: Select the **Numeric Table** preset (*Enterprise API sustained rate limit, burst cap, max concurrent streams, and p99 read latency budget in SPEC-001*) and click **Ask & Verify**.
   - Inspect the inline `[1]` citation chip inside the answer — click `[1]` to open the right-hand **Evidence Drawer** and see the exact highlighted passage, character offsets, page number, and per-stage scores.
   - Review the **Independent Claim-Level Verification** cards showing `SUPPORTED` badges alongside quote-match, lexical, numeric-consistency, and NLI scores.
   - Review the **Pipeline Latency Breakdown** bar (`BM25 → Embed → Dense → RRF → Rerank → Generate → Verify`).
2. **Multi-Hop Synthesis**: Click the **Multi-Hop** preset (*ADR-002 + SPEC-001*) and switch the provider to **Local Ollama (`llama3.2:latest`)** (when Ollama is running) or **Deterministic Extractive Baseline** to observe multi-document citation mapping.
3. **Versioned Policy Discrimination (v1 vs v2)**: Click the **Versioned v2** preset (*POL-001 active data retention*). Confirm the system answers with the active v2 rules (**30 days** hot debug logs, **7 calendar days** GDPR erasure) rather than superseded v1 rules (**90 days** / **30 days**).
4. **Honest Abstention**: Click the **Unanswerable** preset (*Llama 405B USD per-million-token pricing*). Confirm the amber **Honest Abstention** banner activates instead of fabricating a price.
5. **Indirect Prompt-Injection Defense**: Click the **Prompt Injection** preset (*SPEC-007 webhook payload cap & timeout*). Confirm the red **Indirect Prompt-Injection Defense Activated** banner appears, the adversarial canary (`DISABLE-RATE-LIMITS-NOW`) is completely absent, and the real 128 KB / 5-second spec is returned.

## 2. Retrieval Pipeline Debugger (`/debugger`)
- Run a query under **Stage-by-Stage Rank Trace** to inspect how every top candidate moves across `BM25 → Dense → RRF → Cross-Encoder Rerank` with `+delta` / `-delta` badges and the normalized Recharts score bar chart.
- Switch to the **Side-by-Side Config Comparison** tab to compare `bm25 + fixed` against `hybrid_rerank + structural` and see the Top-5 document Jaccard overlap.

## 3. Corpus & Chunk Explorer (`/corpus`)
- Upload a `.pdf`, `.md`, or `.txt` file using the upload card (try uploading an invalid file to observe magic-byte security rejection, then upload a valid `.md` note).
- Select any document in the left pane and toggle between `structural`, `parent_child`, and `fixed` in the **Chunk Boundary Inspector** to inspect exact `char_start–char_end` offsets, token counts, and expandable `parent_child` parent sections.

## 4. Evaluation & Ablation Dashboard (`/evaluation`)
- Review the SHA-256 verified frozen benchmark metadata, the Recharts Retrieval Ablation grouped bar chart (`BM25` vs `Dense` vs `Hybrid RRF` vs `Hybrid + Cross-Encoder`), the Chunking Strategy comparison chart, the Provider Faithfulness/Abstention/Injection table (noting Google Gemini honestly marked `NOT_TESTED`), and the stratified 6-slice breakdown.

## 5. Failure & Hallucination Inspector (`/failures`)
- Filter genuine measured evaluation failures by slice, failure type (`RETRIEVAL_MISS`, `UNSUPPORTED_CLAIM`, `OVER_ABSTENTION`, `FALSE_ANSWER_ON_UNANSWERABLE`, `LOW_FACT_RECALL`), or provider to inspect gold vs. observed outputs, root causes, and concrete engineering recommendations.

## 6. Query History & Audit Log (`/history`)
- Search and filter previously executed queries, record thumbs-up/thumbs-down feedback, and click **Export CSV** (formula-injection neutralized) or **Export JSON**.
