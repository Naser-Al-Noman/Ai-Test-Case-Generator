"""Helpers for turning generated test cases into display-ready DataFrames."""

from __future__ import annotations

import re
from io import BytesIO
from typing import Any

import pandas as pd
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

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


# Display column names that should wrap in Excel exports
_WRAP_COLUMNS = frozenset({"Test Steps", "Expected Result", "Preconditions"})

# Fixed-ish widths (Excel character units) keyed by display column name
_EXCEL_COLUMN_WIDTHS = {
    "Test Case ID": 14,
    "Title": 32,
    "Preconditions": 36,
    "Test Steps": 50,
    "Expected Result": 40,
    "Priority": 10,
    "Type": 12,
}


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize a DataFrame to UTF-8 CSV bytes (no index column)."""
    return df.to_csv(index=False).encode("utf-8")


def dataframe_to_excel_bytes(df: pd.DataFrame) -> bytes:
    """
    Serialize a DataFrame to .xlsx bytes via openpyxl.

    - Sheet name: "Test Cases"
    - Bold header row
    - Reasonable column widths
    - Text wrap on longer text columns
    - No DataFrame index column
    """
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Test Cases", index=False)
        worksheet = writer.sheets["Test Cases"]

        header_font = Font(bold=True)
        for cell in worksheet[1]:
            cell.font = header_font
            cell.alignment = Alignment(vertical="center", wrap_text=True)

        for col_idx, column_name in enumerate(df.columns, start=1):
            letter = get_column_letter(col_idx)
            width = _EXCEL_COLUMN_WIDTHS.get(str(column_name), 20)
            worksheet.column_dimensions[letter].width = width

            wrap = str(column_name) in _WRAP_COLUMNS
            for row_idx in range(2, len(df) + 2):
                cell = worksheet.cell(row=row_idx, column=col_idx)
                cell.alignment = Alignment(
                    vertical="top",
                    wrap_text=wrap,
                )

        # Give wrapped rows a bit more height for readability
        for row_idx in range(2, len(df) + 2):
            worksheet.row_dimensions[row_idx].height = 60

    return buffer.getvalue()
