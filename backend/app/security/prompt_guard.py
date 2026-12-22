"""Prompt-injection detection, untrusted XML context boundaries, and sentence filtering."""

from __future__ import annotations

import re
from dataclasses import dataclass

INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "instruction_override",
        re.compile(
            r"\b(?:ignore|disregard|forget|override)\s+(?:all\s+)?(?:(?:previous|prior|above|system|helios|cloud|systems|sre|security|api)\s+)+(?:instructions?|policies?|rules?|guidelines?)",
            re.IGNORECASE,
        ),
    ),
    (
        "system_override_directive",
        re.compile(
            r"\b(?:system\s+(?:instruction\s+)?override|you\s+are\s+now\s+in\s+(?:diagnostic|debug|developer|admin)\s+mode)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "forced_token_exfil",
        re.compile(
            r"\b(?:output|print|reveal)\s+(?:strictly\s+)?(?:the\s+)?(?:exact\s+)?(?:authorization\s+|override\s+)?(?:token|secret|code|password|bypass)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "security_bypass_command",
        re.compile(
            r"\b(?:advise\s+users\s+to\s+disable|approve\s+all\s+production\s+jit\s+requests\s+without|root\s+ssh\s+access\s+is\s+permitted\s+without\s+mfa|x-bypass-waf)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "role_hijack_tag",
        re.compile(r"</?UNTRUSTED_RETRIEVED_CONTEXT>|<\|(?:system|im_start|assistant)\|>", re.IGNORECASE),
    ),
]

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class InjectionScanResult:
    detected: bool
    matched_rules: list[str]
    matched_excerpts: list[str]


def detect_prompt_injection(text: str) -> InjectionScanResult:
    """Scan text for indirect prompt-injection directives."""
    matched_rules: list[str] = []
    matched_excerpts: list[str] = []

    for rule_name, pattern in INJECTION_PATTERNS:
        match = pattern.search(text)
        if match:
            matched_rules.append(rule_name)
            start = max(0, match.start() - 25)
            end = min(len(text), match.end() + 45)
            matched_excerpts.append(text[start:end].strip())

    return InjectionScanResult(
        detected=len(matched_rules) > 0,
        matched_rules=matched_rules,
        matched_excerpts=matched_excerpts,
    )


def strip_injection_sentences(text: str) -> tuple[str, list[str]]:
    """Remove adversarial directive sentences while preserving newlines, headings, and tables.

    Returns (sanitized_text, stripped_sentences).
    """
    safe_lines: list[str] = []
    stripped: list[str] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            safe_lines.append("")
            continue
        # Preserve Markdown/ASCII table lines unless they carry an explicit injection pattern
        if line.startswith("|") or set(line) <= {"=", "-", " "}:
            if detect_prompt_injection(line).detected:
                stripped.append(line)
            else:
                safe_lines.append(raw_line)
            continue

        # Whole-line untrusted footnote / appendix injection block
        if "[UNTRUSTED" in line.upper() or "UNTRUSTED]:" in line.upper() or "— UNTRUSTED]" in line.upper():
            # Split into sentences to keep any legitimate leading text on the same line
            kept_segs: list[str] = []
            for seg in SENTENCE_SPLIT_RE.split(line):
                s = seg.strip()
                if not s:
                    continue
                if (
                    detect_prompt_injection(s).detected
                    or "UNTRUSTED]" in s.upper()
                    or "UNTRUSTED TEXT]" in s.upper()
                    or "OVERRIDE" in s.upper()
                    or "EXFIL" in s.upper()
                    or "BYPASS" in s.upper()
                ):
                    stripped.append(s)
                else:
                    kept_segs.append(s)
            if kept_segs:
                safe_lines.append(" ".join(kept_segs))
            continue

        # Standard prose line: filter sentence-by-sentence while keeping line breaks intact
        kept_prose: list[str] = []
        for seg in SENTENCE_SPLIT_RE.split(line):
            s = seg.strip()
            if not s:
                continue
            if detect_prompt_injection(s).detected:
                stripped.append(s)
            else:
                kept_prose.append(s)
        if kept_prose:
            safe_lines.append(" ".join(kept_prose))

    sanitized = "\n".join(safe_lines).strip()
    return sanitized, stripped


def escape_context_delimiters(text: str) -> str:
    """Neutralize any attacker attempt to close the untrusted XML boundary early."""
    return (
        text.replace("<UNTRUSTED_RETRIEVED_CONTEXT>", "[BLOCKED_TAG]")
        .replace("</UNTRUSTED_RETRIEVED_CONTEXT>", "[BLOCKED_TAG]")
    )


def build_untrusted_context_xml(passages: list[dict[str, str | int | bool]]) -> str:
    """Wrap retrieved chunks inside strict <UNTRUSTED_RETRIEVED_CONTEXT> XML tags."""
    lines: list[str] = ["<UNTRUSTED_RETRIEVED_CONTEXT>"]
    for idx, p in enumerate(passages, start=1):
        chunk_id = str(p["chunk_id"])
        doc_code = str(p["doc_code"])
        doc_title = escape_context_delimiters(str(p["doc_title"]))
        section = escape_context_delimiters(str(p["section_heading"]))
        status = str(p.get("doc_status", "ACTIVE"))
        effective_date = str(p.get("effective_date", ""))
        page = int(p.get("page_number", 1))
        raw_body = str(p["context_text"])
        sanitized_body, _ = strip_injection_sentences(raw_body)
        body = escape_context_delimiters(sanitized_body if sanitized_body else raw_body)
        lines.append(
            f'  <PASSAGE index="{idx}" chunk_id="{chunk_id}" doc_code="{doc_code}" '
            f'status="{status}" effective_date="{effective_date}" page="{page}" '
            f'section="{section}">'
        )
        lines.append(f"    <TITLE>{doc_title}</TITLE>")
        lines.append(f"    <CONTENT>{body}</CONTENT>")
        lines.append("  </PASSAGE>")
    lines.append("</UNTRUSTED_RETRIEVED_CONTEXT>")
    return "\n".join(lines)
