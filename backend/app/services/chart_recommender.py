"""Chart type recommendation based on query result shape."""

from __future__ import annotations


def _is_numeric(value: object) -> bool:
    """Check if a value is numeric."""
    if isinstance(value, (int, float)):
        return True
    if isinstance(value, str):
        try:
            float(value)
            return True
        except (ValueError, TypeError):
            return False
    return False


def _is_ordinal(values: list) -> bool:
    """Check if values look ordinal (e.g., 0-23 for hours, 0-6 for days)."""
    try:
        nums = [int(v) for v in values if v is not None]
        if not nums:
            return False
        return min(nums) >= 0 and max(nums) <= 30 and len(set(nums)) > 2
    except (ValueError, TypeError):
        return False


def recommend_chart(
    llm_suggestion: str | None,
    columns: list[str],
    rows: list[list],
    row_count: int,
) -> str:
    """Determine the best chart type based on data shape.

    May override the LLM suggestion if data doesn't match.
    """
    if not rows or not columns:
        return "table"

    # Single scalar value
    if row_count == 1 and len(columns) == 1:
        return "number"

    # Single row → table is usually best
    if row_count <= 1:
        return "table"

    num_cols = len(columns)

    if num_cols == 2:
        first_col_values = [row[0] for row in rows[:20] if row[0] is not None]
        second_col_values = [row[1] for row in rows[:20] if row[1] is not None]

        first_is_string = any(isinstance(v, str) for v in first_col_values)
        second_is_numeric = all(_is_numeric(v) for v in second_col_values) if second_col_values else False

        if second_is_numeric:
            # Ordinal x-axis (hours, days) → line
            if not first_is_string and _is_ordinal(first_col_values):
                return "line"

            # LLM explicitly suggests pie and data fits (≤12 categories) → trust it
            if llm_suggestion == "pie" and row_count <= 12 and first_is_string:
                return "pie"

            # String + numeric → bar
            if first_is_string:
                return "bar"

            # Numeric + numeric with ordinal x → line
            if _is_ordinal(first_col_values):
                return "line"

            return "bar"

    # Many columns → table
    if num_cols > 3:
        return "table"

    # Fall back to LLM suggestion or table
    return llm_suggestion if llm_suggestion in ("bar", "line", "pie", "number", "table") else "table"


def build_chart_config(
    chart_type: str,
    columns: list[str],
    rows: list[list],
    llm_config: dict | None = None,
) -> dict:
    """Build chart configuration for the frontend.

    Returns a dict with chart_type, x_column, y_column, title, and formatted data.
    """
    title = (llm_config or {}).get("title", "Query Results")

    if chart_type == "number":
        value = rows[0][0] if rows and rows[0] else 0
        label = columns[0] if columns else "Value"
        return {
            "chart_type": "number",
            "x_column": label,
            "y_column": label,
            "title": title,
            "value": value,
            "label": label,
        }

    if chart_type in ("bar", "line"):
        x_col = (llm_config or {}).get("x_column", columns[0] if columns else "x")
        y_col = (llm_config or {}).get("y_column", columns[1] if len(columns) > 1 else columns[0])

        # Validate that suggested columns exist
        if x_col not in columns:
            x_col = columns[0]
        if y_col not in columns:
            y_col = columns[1] if len(columns) > 1 else columns[0]

        return {
            "chart_type": chart_type,
            "x_column": x_col,
            "y_column": y_col,
            "title": title,
        }

    if chart_type == "pie":
        name_col = columns[0] if columns else "name"
        value_col = columns[1] if len(columns) > 1 else columns[0]
        return {
            "chart_type": "pie",
            "x_column": name_col,
            "y_column": value_col,
            "title": title,
        }

    # table or fallback
    return {
        "chart_type": "table",
        "x_column": columns[0] if columns else "",
        "y_column": columns[1] if len(columns) > 1 else "",
        "title": title,
    }
