"""Tests for the query executor."""

import pytest

from app.services.query_executor import QueryExecutor


class TestQueryExecution:
    @pytest.mark.asyncio
    async def test_valid_select(self, small_db) -> None:
        executor = QueryExecutor(small_db)
        result = await executor.execute("SELECT COUNT(*) AS cnt FROM orders")
        assert result["columns"] == ["cnt"]
        assert result["rows"][0][0] == 5
        assert result["row_count"] == 1

    @pytest.mark.asyncio
    async def test_join_query(self, small_db) -> None:
        executor = QueryExecutor(small_db)
        result = await executor.execute(
            "SELECT d.department_name, COUNT(*) AS cnt "
            "FROM products p JOIN departments d ON p.department_id = d.department_id "
            "GROUP BY d.department_name ORDER BY cnt DESC"
        )
        assert len(result["columns"]) == 2
        # bakery and produce each have 2 products; order depends on DB internals
        assert result["rows"][0][1] == 2  # top count is 2
        assert result["row_count"] == 3

    @pytest.mark.asyncio
    async def test_row_limit(self, small_db) -> None:
        executor = QueryExecutor(small_db)
        result = await executor.execute(
            "SELECT * FROM order_products",
            max_rows=3,
        )
        assert len(result["rows"]) == 3
        assert result["row_count"] == 10  # total is 10
        assert result["truncated"] is True


class TestSQLGuardIntegration:
    @pytest.mark.asyncio
    async def test_drop_blocked(self, small_db) -> None:
        executor = QueryExecutor(small_db)
        with pytest.raises(ValueError, match="validation failed"):
            await executor.execute("DROP TABLE orders")

    @pytest.mark.asyncio
    async def test_delete_blocked(self, small_db) -> None:
        executor = QueryExecutor(small_db)
        with pytest.raises(ValueError, match="validation failed"):
            await executor.execute("DELETE FROM products")

    @pytest.mark.asyncio
    async def test_unknown_table_blocked(self, small_db) -> None:
        executor = QueryExecutor(small_db)
        with pytest.raises(ValueError, match="validation failed"):
            await executor.execute("SELECT * FROM secret_table")


class TestReadOnlyEnforcement:
    @pytest.mark.asyncio
    async def test_view_query_works(self, small_db) -> None:
        executor = QueryExecutor(small_db)
        result = await executor.execute(
            "SELECT * FROM v_order_products_full LIMIT 5"
        )
        assert len(result["columns"]) == 13
        assert len(result["rows"]) <= 5
