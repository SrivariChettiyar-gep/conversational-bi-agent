"""Pytest fixtures for the BI Agent test suite."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock
import json

import duckdb
import pytest

from app.db.schema import get_schema_ddl


@pytest.fixture
def small_db(tmp_path):
    """Create a small DuckDB database with test data."""
    db_path = str(tmp_path / "test.duckdb")
    conn = duckdb.connect(db_path)

    conn.execute("""
        CREATE TABLE departments (
            department_id UTINYINT, department_name VARCHAR
        )
    """)
    conn.execute("""
        INSERT INTO departments VALUES
        (1, 'frozen'), (2, 'bakery'), (3, 'produce')
    """)

    conn.execute("""
        CREATE TABLE aisles (
            aisle_id UTINYINT, aisle_name VARCHAR
        )
    """)
    conn.execute("""
        INSERT INTO aisles VALUES
        (1, 'frozen pizza'), (2, 'bread'), (3, 'fresh fruits')
    """)

    conn.execute("""
        CREATE TABLE products (
            product_id UINTEGER, product_name VARCHAR,
            aisle_id UTINYINT, department_id UTINYINT
        )
    """)
    conn.execute("""
        INSERT INTO products VALUES
        (1, 'Pizza', 1, 1), (2, 'Bread', 2, 2),
        (3, 'Banana', 3, 3), (4, 'Apple', 3, 3),
        (5, 'Muffin', 2, 2)
    """)

    conn.execute("""
        CREATE TABLE orders (
            order_id UINTEGER, user_id UINTEGER, eval_set VARCHAR,
            order_number USMALLINT, order_dow UTINYINT,
            order_hour_of_day UTINYINT, days_since_prior_order FLOAT
        )
    """)
    conn.execute("""
        INSERT INTO orders VALUES
        (1, 1, 'prior', 1, 0, 8, NULL),
        (2, 1, 'prior', 2, 3, 10, 7.0),
        (3, 2, 'prior', 1, 5, 14, NULL),
        (4, 2, 'train', 2, 1, 9, 14.0),
        (5, 3, 'prior', 1, 2, 11, NULL)
    """)

    conn.execute("""
        CREATE TABLE order_products (
            order_id UINTEGER, product_id UINTEGER,
            add_to_cart_order USMALLINT, reordered BOOLEAN
        )
    """)
    conn.execute("""
        INSERT INTO order_products VALUES
        (1, 1, 1, false), (1, 3, 2, false),
        (2, 1, 1, true), (2, 2, 2, false), (2, 4, 3, false),
        (3, 3, 1, false), (3, 5, 2, false),
        (4, 1, 1, true), (4, 3, 2, true),
        (5, 2, 1, false)
    """)

    conn.execute("""
        CREATE VIEW v_order_products_full AS
        SELECT o.order_id, o.user_id, o.eval_set, o.order_number,
               o.order_dow, o.order_hour_of_day, o.days_since_prior_order,
               op.product_id, op.add_to_cart_order, op.reordered,
               p.product_name, a.aisle_name, d.department_name
        FROM order_products op
        JOIN orders o ON op.order_id = o.order_id
        JOIN products p ON op.product_id = p.product_id
        JOIN aisles a ON p.aisle_id = a.aisle_id
        JOIN departments d ON p.department_id = d.department_id
    """)

    conn.close()

    # Reopen in read-only mode
    ro_conn = duckdb.connect(db_path, read_only=True)
    yield ro_conn
    ro_conn.close()


@pytest.fixture
def test_schema(small_db):
    """Schema DDL from the test database."""
    return get_schema_ddl(small_db)


@pytest.fixture
def mock_llm_client():
    """Mock AsyncOpenAI client that returns preset responses."""
    client = AsyncMock()

    def make_response(content: dict):
        choice = MagicMock()
        choice.message.content = json.dumps(content)
        response = MagicMock()
        response.choices = [choice]
        return response

    client._default_response = make_response({
        "sql": "SELECT COUNT(*) AS total FROM orders",
        "explanation": "Counts all orders.",
        "chart_type": "number",
        "chart_config": {"x_column": "total", "y_column": "total", "title": "Total"},
        "is_answerable": True,
        "error_message": None,
    })

    client.chat.completions.create = AsyncMock(
        return_value=client._default_response
    )

    return client, make_response
