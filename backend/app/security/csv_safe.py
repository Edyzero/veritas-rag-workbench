"""CSV formula-injection neutralization for safe spreadsheet export."""

from __future__ import annotations

FORMULA_TRIGGER_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def neutralize_csv_cell(value: object) -> str:
    """Prefix potentially executable spreadsheet formulas with a single quote."""
    if value is None:
        return ""
    text = str(value)
    stripped_leading = text.lstrip(" ")
    if text.startswith(FORMULA_TRIGGER_PREFIXES) or stripped_leading.startswith(FORMULA_TRIGGER_PREFIXES):
        return f"'{text}"
    return text
