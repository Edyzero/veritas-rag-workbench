# Veritas RAG Workbench

[![CI](https://github.com/Edyzero/veritas-rag-workbench/actions/workflows/ci.yml/badge.svg)](https://github.com/Edyzero/veritas-rag-workbench/actions/workflows/ci.yml)

**Does an answer cover the question, and can you trace each claim to evidence?** Veritas lets you follow a technical question from ranked passages to cited claims, compare retrieval strategies, and inspect where the system should have abstained.

[Demo walkthrough](docs/demo-walkthrough.md) · [Architecture](docs/architecture.md) · [Evaluation](reports/evaluation.md) · [Failure analysis](reports/failure-analysis.md)

![Veritas displaying a cited response, claim support scores and ranked passages from an API specification](docs/workbench.png)

## What the benchmark revealed

The [recorded run](reports/evaluation.json) used 45 synthetic engineering documents, 60 development questions and 90 frozen questions. Twenty frozen questions deliberately lack an answer. Both splits share the same corpus.

**Finding the document was easier than answering the question.** Hybrid retrieval with reranking reached 100% document Recall@5 on 70 answerable questions. On multi-document questions, the extractive baseline recovered only 50.6% of required facts. A passage can support every emitted claim while leaving half the question unanswered.

| Generator | Required fact recall | Token F1 | Citation recall | Abstention F1 | Median end-to-end time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Extractive baseline | 74.6% | 38.0% | 94.3% | 90.5% | 404 ms |
| Ollama · llama3.2:latest | 69.4% | 48.5% | 77.9% | 67.9% | 1,400 ms |

Ollama improved token overlap but missed more facts and abstained too often. One output failed schema validation (`eval-027`). Aggregate scoring counted it as an abstention with zero answer credit. The slice tables cover 89 completed Ollama responses. Gemini was untested.

**Was the cross-encoder worth the latency?** In the [retrieval ablation](reports/retrieval-ablation.md), reciprocal rank fusion alone scored 86.2% Recall@1 at 12.6 ms median. Adding the cross-encoder scored 84.8% at 333.8 ms. Both reached 100% Recall@5. I would start with fusion for this corpus and measure answer quality and recalibrate abstention before removing the reranker from the answer pipeline. The debugger computes both sparse and dense scores in every mode, so timings include that shared work.

These are automated measurements on one small dataset. The verifier checks quote alignment, lexical overlap, numbers and optional entailment. Scores lack independent human validation. Canary checks only cover the included injection examples. Model tags can change and latency depends on hardware.

## Run the demo

With Docker Compose, run the following from the repository root. The first build downloads Python and Node dependencies, including PyTorch. The default retrieval models download on first use.

```sh
docker compose up --build
```

Open [the workbench](http://127.0.0.1:5173) or [FastAPI docs](http://127.0.0.1:8000/docs). The demo seeds 12 sample documents into an empty database and uses extractive generation without an API key. The dashboard reads the saved full-corpus report.

1. Choose **API Rate Limits & Latency** and click **Ask & Verify**. Open a citation and compare the supported claims with each part of the question.
2. Try **Out-of-Scope Abstention** and **Untrusted Webhook Spec** to inspect refusal and document filtering.
3. Open **Retrieval Debugger** to compare rankings, then **Failure Inspector** to examine missed facts.

For a lightweight demo without model downloads, set these values in a root `.env` before starting Compose. This is the mode shown in the screenshot. The benchmark uses neural retrieval and NLI.

```dotenv
EMBEDDER_BACKEND=hash
RERANKER_BACKEND=lexical
VERIFIER_NLI_ENABLED=false
```

Keep this single-user app on localhost. It stores documents and query history and has no login or tenant isolation. Use synthetic data. See [security notes](SECURITY.md).

## Develop and evaluate

Use Python 3.12 with uv and Node 20.19+ with npm. Run each block from the repository root in a separate terminal.

```sh
cd backend
uv sync --frozen
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```sh
cd frontend
npm ci
npm run dev
```

For [unit tests, lint and type checks](CONTRIBUTING.md), use the same environments. Run the following from the root to verify the offline pipeline and rerun the extractive benchmark. The benchmark checks input hashes and **replaces the files in reports/**.

```sh
cd backend
uv run python ../scripts/smoke_test.py
uv run python ../evaluation/run_eval.py --rerank-threshold -0.5 --skip-ollama
```

For the provider comparison, run Ollama locally with `llama3.2:latest` installed and omit `--skip-ollama`. See the [methodology](docs/evaluation-methodology.md) for split definitions and threshold selection.

## Code map

| Engineering question | Implementation |
| --- | --- |
| How do chunks and ranking signals affect retrieval? | [Chunking](backend/app/ingestion/chunkers.py) · [Retrieval engine](backend/app/retrieval/engine.py) |
| How does a response become a set of checked claims? | [Pipeline](backend/app/pipeline/orchestrator.py) · [Verifier](backend/app/verification/verifier.py) · [Abstention](backend/app/verification/abstention.py) |
| How are failures measured and surfaced? | [Evaluation runner](evaluation/run_eval.py) · [Metrics](evaluation/metrics.py) · [React inspector](frontend/src/pages/FailureInspectorPage.tsx) |

[MIT license](LICENSE)
