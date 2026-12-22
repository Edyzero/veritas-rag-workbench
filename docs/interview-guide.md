# Technical Interview Guide — 20 RAG, IR & Applied AI Questions

Prepared specifically for AI Engineer, Applied AI Engineer, Machine Learning Engineer, and Python Developer interviews in the United States, anchored directly to architectural choices in **Veritas RAG Workbench**.

---

### 1. Why combine BM25 sparse search with dense embeddings instead of using dense embeddings alone?
Dense bi-encoders (`BAAI/bge-small-en-v1.5`) excel at conceptual paraphrases (e.g., *"how fast do we fail over a broken region?"* → `ADR-002` RTO/RPO), but compress an entire passage into a single 384-dimensional vector, losing high-entropy exact lexical matches such as error codes (`IDEMPOTENCY_PAYLOAD_MISMATCH`), TCP port numbers (`6432`), cipher suites (`X25519MLKEM768`), and document IDs (`POL-001-v2`). BM25 (`rank-bm25` with our technical-identifier tokenizer) nails exact term frequency and rare identifiers. Combining them consistently outperforms either retriever alone on technical documentation.

### 2. Why did you choose Reciprocal Rank Fusion (RRF) over linear score interpolation?
BM25 scores are unbounded positive floats whose scale varies wildly across queries depending on IDF and document length, while cosine similarity sits in `[-1, 1]` and clusters tightly in `[0.55, 0.85]` for BGE embeddings. Linear weighted sums break unless scores are calibrated per query. RRF (`1 / (k + rank_i)` with `k=60`) depends solely on rank order, is hyperparameter-robust, requires zero training data, and rewards documents ranked well by both modalities while still admitting strong single-modality candidates into the top-20 reranking pool.

### 3. Explain the difference between a Bi-Encoder and a Cross-Encoder and why you use both.
A bi-encoder embeds queries and chunks independently so chunk embeddings can be precomputed offline, giving sub-millisecond matrix dot-product search at query time, but it cannot model fine-grained token-to-token cross-attention between the query and passage. A Cross-Encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2`) concatenates `[CLS] query [SEP] passage [SEP]` and runs full transformer self-attention across all tokens—giving substantially higher precision at ranks 1–5 and discriminating subtle version qualifiers (`ACTIVE` v2 vs `SUPERSEDED` v1). Because Cross-Encoder cost is $O(N)$ forward passes per query, we use hybrid RRF to narrow the corpus to top-20 and only rerank those 20 candidates.

### 4. What happens if you increase or decrease the RRF constant $k$ (default 60)?
Small $k$ (e.g., 5–10) heavily privileges rank-1 results from either list, making fusion behave closer to taking the union of top-1s. Large $k$ (e.g., 60–100) flattens the rank curve so consensus across both sparse and dense lists matters more than a single rank-1 outlier. Cormack et al. (2009) showed `k=60` generalizes reliably across IR benchmarks without overfitting.

### 5. Compare your three chunking strategies (`fixed`, `structural`, `parent_child`) and their tradeoffs.
- `fixed` (620-char sliding window, 120-char overlap): predictable token footprint, but can bisect Markdown/PDF tables or split a policy rule from its status header.
- `structural` (heading/paragraph/table-aware, max 1,050 chars): preserves complete Markdown tables and section semantics, giving strong numeric/table accuracy and clean citations.
- `parent_child` (340-char child retrieval chunks expanding to up to 1,600-char parent sections): produces sharper dense vectors for long documents while feeding full section context to the LLM, at the cost of higher index cardinality and potential duplicate-parent crowding in top-N unless deduplicated.

### 6. How do you preserve exact character offsets while still giving embeddings document-level context?
In `DocumentChunk`, `text` stores the exact verbatim substring `raw_text[char_start:char_end]` so the UI Evidence Drawer highlights exact source spans. At indexing time (`HybridRetrievalEngine._build_indexable_text`), we prepend a structured contextual header (`[DOC_CODE | Title | Status: ACTIVE (Effective: ...) | Section: ...]`) to the text fed to BM25, Dense Embedder, and Cross-Encoder. That solves the classic "orphan chunk" problem without corrupting citation spans.

### 7. Why shouldn't you trust the generating LLM to self-report confidence or verify its own citations?
Self-evaluation suffers from correlated hallucination and sycophancy: when a model confabulates a statistic or misreads a superseded policy, it frequently assigns high confidence to its own claim. In Veritas, Stage 5 (`IndependentClaimVerifier`) runs completely independently from the generator, verifying every atomic claim strictly against the text of its cited `chunk_id`s using four orthogonal signals: exact/fuzzy quote match, content-word lexical alignment, strict numeric/identifier consistency, and local NLI Cross-Encoder entailment (`cross-encoder/nli-MiniLM2-L6-H768`).

### 8. How does your verifier catch subtle numeric hallucinations that semantic similarity misses?
Embedding similarity and even some NLI models assign high similarity to *"Enterprise allows 10,000 req/min"* vs. *"Enterprise allows 12,000 req/min"*. Our verifier extracts normalized numeric tokens (`12000`, `99.99%`, `6432`, `30`) from every claim and checks whether they appear in the cited chunks. Any claim with unverified numbers drops `numeric_consistency_score` below `0.5` and is immediately flagged `UNSUPPORTED`.

### 9. How did you design and tune the abstention mechanism without leaking the frozen evaluation set?
We enforce a two-stage abstention policy: (1) a pre-generation gate checking the top Cross-Encoder reranker logit against `MIN_RERANK_SCORE_THRESHOLD`, and (2) a post-verification gate enforcing abstention if 0 generated claims pass independent verification. Crucially, we calibrated `MIN_RERANK_SCORE_THRESHOLD = -0.5` strictly on the separate 60-item `dev_eval.json` split (achieving 0.966 Dev Abstention F1) and never modified the threshold or `frozen_eval.json` after observing frozen scores.

### 10. How do you defend against indirect prompt injection hidden inside retrieved documents?
We use defense-in-depth across three layers:
1. **Detection & Telemetry**: `detect_prompt_injection` scans ingested and retrieved text for role-hijack patterns, instruction overrides, and token-exfiltration directives, lighting up explicit UI defense banners and logging warnings.
2. **Pre-Prompt Sanitization**: `strip_injection_sentences` removes untrusted directive sentences before building the LLM prompt while keeping legitimate factual sentences from the same document intact.
3. **Structural Isolation**: Passages are wrapped inside `<UNTRUSTED_RETRIEVED_CONTEXT>` XML boundaries with closing-tag escaping and explicit anti-execution system prompt rules.

### 11. Why evaluate retrieval independently from generation?
End-to-end answer accuracy conflates two distinct failure modes: *did the retriever find the right evidence?* vs. *did the LLM synthesize it faithfully?*. Measuring Recall@K, MRR@10, and NDCG@10 independently reveals whether improving accuracy requires better retrieval (e.g., multi-hop query decomposition or per-doc diversity) vs. better prompting/generation.

### 12. Why include a Deterministic Extractive Baseline alongside local LLMs?
A zero-LLM extractive baseline serves three critical engineering purposes: (1) it establishes a 100%-offline, fast, deterministic lower-bound benchmark for CI regression testing; (2) it is structurally immune to generative hallucination (`0%` unsupported claim rate); and (3) it quantifies the exact value-add of an LLM (better multi-hop synthesis and readability) versus its risk (latency, token cost, and non-zero unsupported claims).

### 13. How do you ensure structured JSON outputs from local Ollama models don't break downstream parsing?
Pydantic's default `.model_json_schema()` emits `$defs` and `$ref` definitions that can trip smaller llama.cpp GBNF grammar engines. We emit a flattened schema (`build_flattened_json_schema()`) with zero `$ref` pointers, run at `temperature=0`, apply bounded retries and timeouts, store `raw_model_output` verbatim for debugging, and validate strictly through Pydantic v2 `StructuredAnswerOutput` before verification.

### 14. How do you handle temporal/versioned policy documents where v1 and v2 both contain matching keywords?
First, the parser extracts `Status: ACTIVE` / `SUPERSEDED` and `Effective Date` metadata into indexed chunk headers so the Cross-Encoder sees status directly alongside text. Second, our system prompt explicitly instructs the model to prefer `ACTIVE` over `SUPERSEDED` rules and note supersession. Third, we include a dedicated `temporal_versioning` evaluation slice (12 frozen items) specifically measuring whether v2 rules win over v1 rules.

### 15. How do you prevent dev/eval data leakage and benchmark tampering?
`evaluation/corpus_generator.py` enforces zero ID overlap, zero exact question overlap, and a maximum normalized token Jaccard similarity audit (`0.381 < 0.72` threshold) between the 60-item Dev split and 90-item Frozen Eval split. `data/manifests/eval_manifest.sha256.json` locks SHA-256 checksums of all manifests, and `evaluation/run_eval.py` refuses to execute if any checksum mismatches (tested in `tests/test_eval_integrity.py`).

### 16. What upload and export security controls did you implement?
Uploads undergo magic-byte validation (`%PDF-` header + `pypdf` parse check for PDFs, binary-byte rejection + strict UTF-8 decoding for `.md`/`.txt`), configurable size (`MAX_UPLOAD_SIZE_MB`) and PDF page caps (`MAX_PDF_PAGES`), path-traversal rejection (`..`, absolute paths, drive prefixes), UUID-based disk filenames, and SHA-256 deduplication. CSV exports run every cell through `neutralize_csv_cell` to prefix spreadsheet formula triggers (`=`, `+`, `-`, `@`, `\t`, `\r`) with a single quote.

### 17. How do you handle incremental index updates when documents are uploaded, reindexed, or deleted?
Every mutation endpoint (`/api/documents/upload`, `/reindex`, `DELETE`) commits atomically to SQLAlchemy (`ON DELETE CASCADE` cleans up `document_chunks`) and invalidates the affected strategy cache in `HybridRetrievalEngine`. At current scale (~100–50k chunks), lazy rebuilds take milliseconds; at larger scale, we would persist chunk vectors in `pgvector` or Qdrant and maintain an incremental BM25 inverted index (Elasticsearch / OpenSearch / Tantivy) updated asynchronously via a CDC event queue (Kafka).

### 18. How would you scale Veritas RAG Workbench from 45 documents to 10M+ chunks in production?
1. **Vector Storage**: Replace in-memory NumPy matrix search with sharded HNSW + int8/PQ scalar quantization (e.g., Qdrant, Milvus, or PostgreSQL `pgvector` HNSW with tenant-partitioned indexes).
2. **Sparse Search**: Replace in-memory `rank-bm25` with OpenSearch/Elasticsearch BM25 (or Tantivy/BM25S) supporting real-time incremental segment refreshes and metadata pre-filtering (`status=ACTIVE`, `tenant_id=...`).
3. **Embedding & Reranking Services**: Serve `bge-small` and Cross-Encoder/NLI models on dedicated GPU inference replicas (ONNX Runtime / TensorRT / Triton) with dynamic batching.
4. **Multi-Tenancy & ACLs**: Enforce document-level ACLs as pre-filters inside both sparse and dense queries—never post-filtering after top-K retrieval, which leaks recall or causes empty results.
5. **Async Telemetry**: Ship retrieval traces and verification logs asynchronously to ClickHouse/OpenTelemetry rather than blocking API responses on large audit inserts.

### 19. What are the biggest failure modes you observed in your real benchmarks, and how would you fix them next?
In our real measured runs (documented in `reports/failure-analysis.md`), the primary failure modes are: (a) **multi-hop second-hop retrieval misses** when multiple chunks from Document A crowd out Document B in top-5—solvable via per-document diversity capping in RRF (max 2 chunks per doc) and lightweight query decomposition; (b) **partial/unsupported paraphrase drift** in small 3B local models—solvable via claim-level self-repair loops triggered by Stage 5 verification; and (c) **borderline false answers on Helios-adjacent unanswerable queries**—solvable by adding an explicit entity/noun-phrase grounding gate alongside the Cross-Encoder logit threshold.

### 20. How do you prevent regressions in a RAG system over time?
Treat RAG quality like software CI: run deterministic unit tests for chunk offsets, RRF math, prompt-injection sanitization, CSV safety, and manifest SHA-256 on every pull request (zero external API cost), and run the frozen 90-item neural benchmark as a scheduled/pre-release evaluation gate enforcing hard thresholds on Recall@5, Claim Faithfulness, Abstention F1, and Injection Resistance (just as Helios `POL-004-v2` requires!).
