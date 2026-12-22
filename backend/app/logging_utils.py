"""Structured, sanitized JSON logging utilities."""

from __future__ import annotations

import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

SECRET_PATTERNS = [
    re.compile(r"(AIza[0-9A-Za-z\-_]{20,})"),
    re.compile(r"(Bearer\s+[A-Za-z0-9\-_\.=]+)", re.IGNORECASE),
    re.compile(r"((?:api[_-]?key|token|secret|password)\s*[=:]\s*['\"]?)([^\s'\",;]+)", re.IGNORECASE),
]

REDACTED_KEYS = {"api_key", "gemini_api_key", "authorization", "password", "secret", "raw_text", "corpus_payload"}


def sanitize_text(value: str, max_len: int = 400) -> str:
    """Redact potential secrets and bound logged string length."""
    cleaned = value
    for pat in SECRET_PATTERNS:
        if pat.groups >= 2:
            cleaned = pat.sub(r"\1[REDACTED]", cleaned)
        else:
            cleaned = pat.sub("[REDACTED]", cleaned)
    if len(cleaned) > max_len:
        return cleaned[:max_len] + "...[truncated]"
    return cleaned


def sanitize_dict(data: dict[str, Any]) -> dict[str, Any]:
    """Recursively sanitize a structured log payload."""
    out: dict[str, Any] = {}
    for k, v in data.items():
        if k.lower() in REDACTED_KEYS:
            out[k] = "[REDACTED]"
        elif isinstance(v, str):
            out[k] = sanitize_text(v)
        elif isinstance(v, dict):
            out[k] = sanitize_dict(v)
        elif isinstance(v, list):
            out[k] = [sanitize_text(x) if isinstance(x, str) else x for x in v[:20]]
        else:
            out[k] = v
    return out


class SanitizedJsonFormatter(logging.Formatter):
    """Emit structured single-line JSON logs with secret redaction."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": sanitize_text(record.getMessage(), max_len=500),
        }
        extra_data = getattr(record, "structured_data", None)
        if isinstance(extra_data, dict):
            payload["data"] = sanitize_dict(extra_data)
        if record.exc_info and record.exc_info[1] is not None:
            payload["exception"] = sanitize_text(str(record.exc_info[1]), max_len=300)
        return json.dumps(payload, ensure_ascii=True)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger with SanitizedJsonFormatter."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    handler = logging.StreamHandler()
    handler.setFormatter(SanitizedJsonFormatter())
    root.handlers = [handler]
