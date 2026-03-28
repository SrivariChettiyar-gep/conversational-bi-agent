"""Tests for Layer 3: SQL static analysis guard."""

from app.services.sql_guard import validate_generated_sql


class TestValidSQL:
    def test_simple_select_passes(self) -> None:
        result = validate_generated_sql("SELECT * FROM products LIMIT 10")
        assert result.is_safe is True

    def test_cte_passes(self) -> None:
        sql = (
            "WITH counts AS (SELECT department_id, COUNT(*) AS cnt FROM products "
            "GROUP BY department_id) SELECT * FROM counts ORDER BY cnt DESC"
        )
        result = validate_generated_sql(sql)
        assert result.is_safe is True

    def test_view_passes(self) -> None:
        result = validate_generated_sql(
            "SELECT * FROM v_order_products_full LIMIT 5"
        )
        assert result.is_safe is True

    def test_join_passes(self) -> None:
        sql = (
            "SELECT p.product_name, d.department_name "
            "FROM products p JOIN departments d ON p.department_id = d.department_id "
            "LIMIT 10"
        )
        result = validate_generated_sql(sql)
        assert result.is_safe is True

    def test_trailing_semicolon_stripped(self) -> None:
        result = validate_generated_sql("SELECT COUNT(*) FROM orders;")
        assert result.is_safe is True


class TestBlockedDDLDML:
    def test_drop_blocked(self) -> None:
        result = validate_generated_sql("DROP TABLE orders")
        assert result.is_safe is False

    def test_update_blocked(self) -> None:
        result = validate_generated_sql("UPDATE orders SET user_id = 1")
        assert result.is_safe is False

    def test_delete_blocked(self) -> None:
        result = validate_generated_sql("DELETE FROM products")
        assert result.is_safe is False

    def test_insert_blocked(self) -> None:
        result = validate_generated_sql(
            "INSERT INTO orders VALUES (1,1,'a',1,1,1,1)"
        )
        assert result.is_safe is False

    def test_create_table_blocked(self) -> None:
        result = validate_generated_sql(
            "CREATE TABLE evil AS SELECT * FROM orders"
        )
        assert result.is_safe is False


class TestStackedAndUnknown:
    def test_stacked_query_blocked(self) -> None:
        result = validate_generated_sql("SELECT 1; DROP TABLE orders")
        assert result.is_safe is False

    def test_unknown_table_blocked(self) -> None:
        result = validate_generated_sql("SELECT * FROM secret_passwords")
        assert result.is_safe is False

    def test_file_read_blocked(self) -> None:
        result = validate_generated_sql("SELECT * FROM read_csv('/etc/passwd')")
        assert result.is_safe is False


class TestNesting:
    def test_deep_nesting_blocked(self) -> None:
        sql = (
            "SELECT * FROM ("
            "  SELECT * FROM ("
            "    SELECT * FROM ("
            "      SELECT * FROM ("
            "        SELECT * FROM orders"
            "      ) a"
            "    ) b"
            "  ) c"
            ") d"
        )
        result = validate_generated_sql(sql)
        assert result.is_safe is False
        assert any("depth" in e.lower() for e in result.errors)


class TestEmpty:
    def test_empty_sql_blocked(self) -> None:
        result = validate_generated_sql("")
        assert result.is_safe is False

    def test_whitespace_only_blocked(self) -> None:
        result = validate_generated_sql("   ")
        assert result.is_safe is False
