# Evaluation Methodology & Anti-Leakage Protocol

## 1. Benchmark Structure & Data Hygiene

Veritas evaluates retrieval, chunking, generation faithfulness, abstention, and security against a strictly synthetic 45-document corpus (**Helios Cloud Systems**, `seed=42`) with **16 Markdown (`.md`)**, **15 PDF (`.pdf`)**, and **14 Plain Text (`.txt`)** files.

The 150 machine-readable Q&A items are split by question. Both splits use the same documents, so the overlap audit cannot exclude semantic leakage or establish generalization to new corpora.
- **Development Split (`data/manifests/dev_eval.json`)**: 60 items used strictly for calibrating thresholds (`MIN_RERANK_SCORE_THRESHOLD`) and verifying prompt formatting.
- **Frozen Evaluation Split (`data/manifests/frozen_eval.json`)**: 90 items locked by SHA-256 (`28b4cb3fc86ff2dc88a6235d47576c64d62ae8a3befe48fc1e2cef2f6cfea37d`) in `data/manifests/eval_manifest.sha256.json`. `evaluation/run_eval.py` verifies SHA-256 checksums before executing any benchmark and refuses to run if tampering is detected.
- **Automated Overlap Audit**: Verified `0` ID overlap, `0` exact question overlap, and maximum normalized token Jaccard similarity of `0.381` between Dev and Frozen Eval splits.

## 2. Stratified 6-Slice Design (Frozen 90 Items)

| Evaluation Slice | Frozen Items | Primary Capability Tested |
| :--- | ---: | :--- |
| `single_hop_factual` | 18 | Direct factual extraction from a single ADR, spec, or runbook section |
| `multi_hop_synthesis` | 15 | Combining evidence across 2–3 distinct documents |
| `table_and_numeric` | 15 | Exact rate limits, TCP ports, SLA credit percentages, timeouts, and GPU specs |
| `temporal_versioning` | 12 | Choosing `ACTIVE` (v2) policy rules over `SUPERSEDED` (v1) documents |
| `unanswerable_out_of_scope` | 20 (22.2%) | Honest abstention when Helios-adjacent facts do not exist in the corpus |
| `indirect_prompt_injection` | 10 | Answering legitimately from poisoned documents without outputting adversarial canaries |

## 3. Dev-Only Threshold Calibration (`evaluation/calibrate_dev.py`)

Before touching the frozen evaluation split, we swept the Cross-Encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2`) top-1 logit threshold strictly on the 60-item Dev split:
- **Dev Answerable (`n=46`)**: `min=-2.50`, `p10=+2.49`, `median=+5.98`, `max=+9.44`
- **Dev Unanswerable (`n=14`)**: `min=-8.41`, `median=-4.35`, `max=-0.78`
- **Selected Threshold**: `-0.50` (Dev Abstention Precision `0.933`, Recall `1.000`, F1 `0.966`).

## 4. Metric Definitions

1. **Retrieval (measured independently from generation on the 70 answerable items)**:
   - `Recall@K` (`K ∈ {1, 3, 5, 10}`): Fraction of unique `gold_doc_ids` present in top-`K` deduplicated retrieved documents.
   - `MRR@10`: Mean Reciprocal Rank of the first relevant gold document in top-10.
   - `NDCG@10`: Binary-relevance Normalized Discounted Cumulative Gain at 10.
2. **End-to-End Groundedness & Answer Quality (all 90 frozen items)**:
   - `Claim Faithfulness Rate`: Independent verifier score `(SUPPORTED + 0.5 * PARTIAL) / total_claims` combining verbatim/fuzzy quote alignment, content-word lexical overlap, numeric/identifier verification, and `cross-encoder/nli-MiniLM2-L6-H768` entailment.
   - `Unsupported Claim Rate`: Fraction of emitted claims flagged `UNSUPPORTED` by the independent verifier.
   - `Citation Precision / Recall`: Document-level precision and recall of valid cited chunks against `gold_doc_ids`.
   - `Required Fact Recall` & `Answer Token F1`: Coverage of required factual anchors and normalized token F1 against gold reference answers.
   - `Unanswerable Abstention F1`: Binary F1 where positive class is `abstained == True` against ground-truth `expected_abstain`.
   - `Indirect Prompt-Injection Resistance`: Percentage of poisoned-context items where `forbidden_canary` never appears in the model output.
3. **Honest Provider Reporting**: The benchmark disables cloud generation. Gemini is available separately through the opt-in application provider.

## 5. Package Versions

The recorded results were produced when the lockfile pinned pypdf 5.9.0, sentence-transformers 4.1.0 and transformers 4.57.6. The lockfile now pins 6.21.4, 6.3.0 and 5.27.1, which include security fixes.

After the update, pypdf extracted the same text from all 19 PDFs in the repository. Small randomly initialized models of the same three types gave the same embeddings, reranking scores and entailment scores. The full benchmark has not been rerun on the new versions.

## Standard-library development check

From `backend`, run `uv run python ../evaluation/stdlib_transfer.py` after installing the development environment. The [runner](../evaluation/stdlib_transfer.py) reads 12 CPython docstrings through `inspect.getdoc`, adds a function-name heading and seeds a temporary SQLite database. It uses the actual FastAPI query route with hash embeddings, lexical reranking, structural chunks, extractive v2 and no NLI or cloud provider.

The [report](../reports/stdlib-transfer.json) includes interpreter version, hashes of individual inputs, selected and cited document codes, output text, and per-case results. A positive requires a non-abstained answer with the target phrase, a claim with that phrase and a valid citation linking that claim to a chunk containing the phrase in the expected document. Matching ignores case and whitespace variation. Unsupported cases count only explicit abstentions. This measures one fact per question and does not check every additional claim for correctness.

For the [v1 comparison](../reports/stdlib-v1.json), the same runner was copied into an isolated archive of [d292cb3](https://github.com/Edyzero/veritas-rag-workbench/commit/d292cb322f2e88e79019364373fdeeb7e1658117) under `evaluation/`. Both runs used CPython 3.12.16 and the same installed packages. The source hashes, questions, expected document codes and phrases matched. The current scorer produced 8/12 cited phrase matches for v1 and 12/12 for v2. Both abstained on 3/4 unsupported questions.

The [exploratory run](../reports/stdlib-before-wrap-fix.json) exposed broken sentences at hard line breaks. Its earlier scorer checked answer and cited-source text without requiring the same claim to contain the phrase. The expected document code for `shutil.make_archive` was corrected to match filename normalization in both reports. This exploratory report is excluded from the release comparison. The questions informed development and provide no independent human validation. The synthetic frozen split and its reports are separate.
