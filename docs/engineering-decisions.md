# Engineering Decisions & Tradeoffs

## 1. Independent Claim Verification Decoupled from Generation
- **Decision**: Compute claim verification badges (`SUPPORTED`, `PARTIAL`, `UNSUPPORTED`) in a dedicated module (`backend/app/verification/verifier.py`) combining exact/fuzzy quote alignment, content-word lexical overlap, numeric/identifier consistency, and optional local NLI Cross-Encoder entailment (`cross-encoder/nli-MiniLM2-L6-H768`).
- **Why**: Asking the generating LLM to self-grade its own groundedness suffers from correlated hallucination and sycophancy. Adding explicit numeric consistency checking catches subtle enterprise RAG failures where an LLM paraphrases a sentence accurately but alters a rate limit (`12,000` → `10,000`) or port number.

## 2. Two-Stage Deterministic Abstention Policy
- **Decision**: Gate queries both **pre-generation** (via Dev-calibrated Cross-Encoder logit threshold) and **post-verification** (abstain if independent verification finds 0 supported/partial claims or critically low groundedness under weak retrieval).
- **Why**: Smaller local LLMs (`llama3.2:latest`, 3B parameters) can occasionally fabricate plausible-sounding answers when fed partially related documents for out-of-scope queries (e.g., asking for USD pricing when an API tier table exists without prices). A calibrated pre-generation reranker gate stops unanswerable queries early, saving LLM latency and preventing hallucinations.

## 3. Flattened GBNF-Friendly JSON Schema for Local Ollama
- **Decision**: Generate an explicit flattened JSON Schema (`build_flattened_json_schema()`) with zero `$defs` or `$ref` pointers for Ollama's `/api/chat` `format` parameter, paired with `temperature=0` and Pydantic v2 post-validation.
- **Why**: Standard Pydantic `.model_json_schema()` emits nested `$defs`/`$ref` blocks that older or smaller llama.cpp GBNF grammar compilers handle inconsistently. Flattening guarantees reliable structured JSON generation across `llama3.2:latest` and `deepseek-r1:14b`.

## 4. Defense-in-Depth Against Indirect Prompt Injection
- **Decision**: Combine three independent layers: (1) ingestion/retrieval-time pattern detection (`detect_prompt_injection`), (2) sentence-level untrusted directive stripping (`strip_injection_sentences`) before prompt assembly, and (3) strict `<UNTRUSTED_RETRIEVED_CONTEXT>` XML delimiting with closing-tag escaping and explicit anti-injection system instructions.
- **Why**: Prompt wording alone is frequently bypassed by smaller instruction-tuned LLMs. Pairing deterministic sanitization with structural XML boundaries and explicit UI warning banners gives operators full visibility when a poisoned document enters retrieval.

## 5. Strict Zero-Silent-Egress Cloud Opt-In
- **Decision**: Require BOTH `ENABLE_CLOUD_PROVIDERS=true` AND a non-empty `GEMINI_API_KEY` AND explicit per-request `provider="gemini"` selection before importing or invoking `google-genai`.
- **Why**: Engineering and security policy corpora often contain confidential internal architectures. Local-first execution (extractive baseline + local Ollama) prevents accidental third-party data leakage and ensures reproducible offline CI.

## 6. SQLite WAL Default with PostgreSQL Compatibility
- **Decision**: Use SQLAlchemy 2.0 ORM with Alembic migrations and SQLite WAL mode (`PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON;`) by default, plus optional PostgreSQL (`psycopg` v3) via `DATABASE_URL` and a Docker Compose `postgres` profile.
- **Why**: Reviewers and recruiters can launch the entire stack in seconds with zero external database setup while retaining production-ready relational persistence, migrations, and PostgreSQL scale-out capability.
