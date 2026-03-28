"""Schema metadata builder for LLM prompt injection."""

from __future__ import annotations

import duckdb
from loguru import logger


def get_schema_metadata(conn: duckdb.DuckDBPyConnection) -> dict:
    """Return table names, column names+types, row counts, and sample values."""
    tables_info = []

    tables = conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'main' AND table_type = 'BASE TABLE' "
        "ORDER BY table_name"
    ).fetchall()

    for (table_name,) in tables:
        columns = conn.execute(
            "SELECT column_name, data_type "
            "FROM information_schema.columns "
            "WHERE table_schema = 'main' AND table_name = ? "
            "ORDER BY ordinal_position",
            [table_name],
        ).fetchall()

        row_count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]

        sample_rows = conn.execute(
            f"SELECT * FROM {table_name} LIMIT 3"
        ).fetchall()
        sample_columns = [col[0] for col in conn.description]

        tables_info.append({
            "table_name": table_name,
            "columns": [{"name": c[0], "type": c[1]} for c in columns],
            "row_count": row_count,
            "sample_rows": [
                dict(zip(sample_columns, row)) for row in sample_rows
            ],
        })

    # Include views
    views = conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'main' AND table_type = 'VIEW' "
        "ORDER BY table_name"
    ).fetchall()

    for (view_name,) in views:
        columns = conn.execute(
            "SELECT column_name, data_type "
            "FROM information_schema.columns "
            "WHERE table_schema = 'main' AND table_name = ? "
            "ORDER BY ordinal_position",
            [view_name],
        ).fetchall()

        tables_info.append({
            "table_name": view_name,
            "columns": [{"name": c[0], "type": c[1]} for c in columns],
            "row_count": None,
            "sample_rows": [],
            "is_view": True,
        })

    return {"tables": tables_info}


def get_schema_ddl(conn: duckdb.DuckDBPyConnection) -> str:
    """Return CREATE TABLE DDL string formatted for LLM prompt injection.

    Includes column types, sample values as comments, and the view definition.
    """
    lines: list[str] = []

    tables = conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'main' AND table_type = 'BASE TABLE' "
        "ORDER BY table_name"
    ).fetchall()

    for (table_name,) in tables:
        columns = conn.execute(
            "SELECT column_name, data_type "
            "FROM information_schema.columns "
            "WHERE table_schema = 'main' AND table_name = ? "
            "ORDER BY ordinal_position",
            [table_name],
        ).fetchall()

        row_count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]

        # Get sample values for each column
        sample_rows = conn.execute(
            f"SELECT * FROM {table_name} LIMIT 3"
        ).fetchall()
        sample_columns = [col[0] for col in conn.description]

        # Build CREATE TABLE DDL
        lines.append(f"-- {table_name}: {row_count:,} rows")
        lines.append(f"CREATE TABLE {table_name} (")

        col_lines = []
        for i, (col_name, col_type) in enumerate(columns):
            # Gather sample values for this column
            col_idx = sample_columns.index(col_name) if col_name in sample_columns else i
            samples = []
            for row in sample_rows:
                if col_idx < len(row) and row[col_idx] is not None:
                    samples.append(str(row[col_idx]))

            sample_str = f"  -- e.g. {', '.join(samples[:3])}" if samples else ""
            col_lines.append(f"    {col_name} {col_type}{sample_str}")

        lines.append(",\n".join(col_lines))
        lines.append(");\n")

    # Add the view definition
    lines.append("-- Denormalized view joining all tables (simplifies most queries)")
    lines.append("""CREATE VIEW v_order_products_full AS
SELECT o.order_id, o.user_id, o.eval_set, o.order_number,
       o.order_dow, o.order_hour_of_day, o.days_since_prior_order,
       op.product_id, op.add_to_cart_order, op.reordered,
       p.product_name, a.aisle_name, d.department_name
FROM order_products op
JOIN orders o ON op.order_id = o.order_id
JOIN products p ON op.product_id = p.product_id
JOIN aisles a ON p.aisle_id = a.aisle_id
JOIN departments d ON p.department_id = d.department_id;""")

    ddl = "\n".join(lines)
    logger.debug("Generated schema DDL ({} chars)", len(ddl))
    return ddl


def get_table_relationships() -> list[dict]:
    """Return hardcoded join paths (these don't change)."""
    return [
        {
            "from_table": "products",
            "to_table": "departments",
            "join": "products.department_id = departments.department_id",
            "description": "Product belongs to a department",
        },
        {
            "from_table": "products",
            "to_table": "aisles",
            "join": "products.aisle_id = aisles.aisle_id",
            "description": "Product belongs to an aisle",
        },
        {
            "from_table": "order_products",
            "to_table": "orders",
            "join": "order_products.order_id = orders.order_id",
            "description": "Order product line item belongs to an order",
        },
        {
            "from_table": "order_products",
            "to_table": "products",
            "join": "order_products.product_id = products.product_id",
            "description": "Order product line item references a product",
        },
    ]
