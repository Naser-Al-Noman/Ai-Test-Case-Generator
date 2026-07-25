"""Helpers for turning generated test cases into display-ready DataFrames."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

COLUMN_ORDER = [
    "id",
    "title",
    "preconditions",
    "steps",
    "expected_result",
    "priority",
    "type",
]

DISPLAY_COLUMNS = {
    "id": "Test Case ID",
    "title": "Title",
    "preconditions": "Preconditions",
    "steps": "Test Steps",
    "expected_result": "Expected Result",
    "priority": "Priority",
    "type": "Type",
}


def format_steps(steps: Any) -> str:
    """Normalize steps to a single readable multi-line string."""
    if steps is None:
        return ""
    if isinstance(steps, list):
        parts: list[str] = []
        for i, step in enumerate(steps, start=1):
            text = str(step).strip()
            if not text:
                continue
            if re.match(r"^\d+[\.\)]\s+", text):
                parts.append(text)
            else:
                parts.append(f"{i}. {text}")
        return "\n".join(parts)
    return str(steps).strip()


def test_cases_to_dataframe(test_cases: list[dict[str, Any]]) -> pd.DataFrame:
    """
    Convert a list of test case dicts into a display-ready DataFrame.

    Column order is fixed; columns are renamed to human-readable headers.
    """
    if not test_cases:
        empty = pd.DataFrame(columns=COLUMN_ORDER)
        return empty.rename(columns=DISPLAY_COLUMNS)

    rows: list[dict[str, str]] = []
    for case in test_cases:
        row = {key: case.get(key, "") for key in COLUMN_ORDER}
        row["steps"] = format_steps(row.get("steps"))
        for key in COLUMN_ORDER:
            if key == "steps":
                continue
            value = row.get(key)
            row[key] = "" if value is None else str(value)
        rows.append(row)

    df = pd.DataFrame(rows, columns=COLUMN_ORDER)
    return df.rename(columns=DISPLAY_COLUMNS)


def type_summary(df: pd.DataFrame) -> str:
    """Build a short summary like '8 test cases — 4 Positive, 2 Negative, 2 Edge'."""
    if df is None or df.empty:
        return "0 test cases"

    type_col = "Type" if "Type" in df.columns else "type"
    counts = df[type_col].value_counts() if type_col in df.columns else {}

    total = len(df)
    parts: list[str] = []
    for label in ("Positive", "Negative", "Edge"):
        count = int(counts.get(label, 0)) if hasattr(counts, "get") else 0
        if count:
            parts.append(f"{count} {label}")

    # Include any unexpected type labels
    known = {"Positive", "Negative", "Edge"}
    if hasattr(counts, "items"):
        for label, count in counts.items():
            if label not in known and count:
                parts.append(f"{int(count)} {label}")

    detail = ", ".join(parts) if parts else "no type breakdown"
    return f"{total} test case{'s' if total != 1 else ''} — {detail}"
