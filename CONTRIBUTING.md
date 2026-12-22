# Contributing to Veritas RAG Workbench

Thank you for your interest in contributing to **Veritas RAG Workbench**!

## Local Development Workflow

1. **Backend (Python 3.12 via `uv`)**:
   ```bash
   cd backend
   uv sync --frozen
   uv run ruff check app ../evaluation ../scripts ../tests
   uv run mypy app
   uv run pytest --cov=app
   ```
2. **Frontend (React + TypeScript + Vite)**:
   ```bash
   cd frontend
   npm ci
   npm run lint
   npm run typecheck
   npm run test
   npm run build
   ```

## Evaluation Integrity Rules

- **Never modify `data/manifests/frozen_eval.json`** to tune or inflate benchmark scores.
- Tune prompts, chunking heuristics, and thresholds strictly against `data/manifests/dev_eval.json`.
- Any evaluation run against the frozen benchmark must pass the SHA-256 manifest verification check in `evaluation/run_eval.py`.
- All corpus documents must remain 100% synthetic (Helios Cloud Systems) with zero proprietary or copyrighted material.
