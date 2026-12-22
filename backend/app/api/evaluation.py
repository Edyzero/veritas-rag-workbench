"""Evaluation report and failure analysis endpoints backed by reports/evaluation.json."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends

from app.dependencies import AppContainer, get_container

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


def _load_report(container: AppContainer) -> dict[str, Any] | None:
    report_path = container.settings.resolved_eval_report_path()
    if not report_path.exists():
        return None
    data: dict[str, Any] = json.loads(report_path.read_text(encoding="utf-8"))
    return data


@router.get("/report")
def get_evaluation_report(
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    report = _load_report(container)
    if report is None:
        return {
            "available": False,
            "message": "Evaluation report not generated yet. Run evaluation/run_eval.py to produce real measured benchmarks.",
        }
    return {"available": True, **report}


@router.get("/failures")
def get_evaluation_failures(
    slice_name: str | None = None,
    failure_type: str | None = None,
    provider: str | None = None,
    search: str | None = None,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    report = _load_report(container)
    if report is None:
        return {"available": False, "total": 0, "failures": []}

    failures: list[dict[str, Any]] = list(report.get("failures", []))
    if slice_name:
        failures = [f for f in failures if f.get("slice") == slice_name]
    if failure_type:
        failures = [f for f in failures if f.get("failure_type") == failure_type]
    if provider:
        failures = [f for f in failures if f.get("provider") == provider]
    if search:
        needle = search.lower().strip()
        failures = [
            f
            for f in failures
            if needle in str(f.get("question", "")).lower()
            or needle in str(f.get("item_id", "")).lower()
            or needle in str(f.get("root_cause", "")).lower()
            or needle in str(f.get("model_answer", "")).lower()
        ]

    return {
        "available": True,
        "total": len(failures),
        "failures": failures,
    }
