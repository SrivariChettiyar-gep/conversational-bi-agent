"""Execute SQL against DuckDB with timeout, safety checks, and row limits."""

from __future__ import annotations

import asyncio
import time

import duckdb
from loguru import logger

from app.services.sql_guard import validate_generated_sql


class QueryExecutor:
    """Executes validated SQL queries against DuckDB."""

    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self._conn = conn

    def _run_query(self, sql: str, max_rows: int) -> dict:
        """Synchronous query execution (called via asyncio.to_thread)."""
        cursor = self._conn.cursor()
        try:
            # Execute the limited query
            limited_sql = f"SELECT * FROM ({sql}) AS _limited LIMIT {max_rows}"
            cursor.execute(limited_sql)

            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()
            # Convert to plain lists for JSON serialization
            rows = [list(row) for row in rows]

            return {"columns": columns, "rows": rows}
        finally:
            cursor.close()

    def _get_row_count(self, sql: str) -> int | None:
        """Get total row count for the query (separate from limited fetch)."""
        cursor = self._conn.cursor()
        try:
            count_sql = f"SELECT COUNT(*) FROM ({sql}) AS _count"
            cursor.execute(count_sql)
            return cursor.fetchone()[0]
        except Exception:
            return None
        finally:
            cursor.close()

    async def execute(
        self,
        sql: str,
        timeout: int = 30,
        max_rows: int = 500,
    ) -> dict:
        """Execute SQL with safety validation, timeout, and row limit.

        Returns: {columns, rows, row_count, truncated}
        Raises on critical errors.
        """
        # Layer 3: SQL static analysis
        validation = validate_generated_sql(sql)
        if not validation.is_safe:
            error_msg = "; ".join(validation.errors)
            logger.warning("SQL blocked by sql_guard: {}", error_msg)
            raise ValueError(f"SQL validation failed: {error_msg}")

        cleaned_sql = validation.sql

        start_time = time.perf_counter()
        try:
            # Execute with timeout
            result = await asyncio.wait_for(
                asyncio.to_thread(self._run_query, cleaned_sql, max_rows),
                timeout=timeout,
            )
        except asyncio.TimeoutError:
            logger.warning("Query timed out after {}s: {}", timeout, cleaned_sql[:200])
            raise TimeoutError(
                f"Query took longer than {timeout} seconds. "
                "Try a more specific question or add a LIMIT."
            )
        except duckdb.PermissionException as e:
            logger.critical("READ-ONLY VIOLATION: {}", e)
            raise PermissionError(
                "Query attempted a write operation. This is blocked by the read-only database."
            )
        except duckdb.Error as e:
            error_str = str(e)
            logger.error("DuckDB error: {}", error_str)

            # Friendly messages for common errors
            if "does not exist" in error_str.lower():
                raise ValueError(
                    f"Column or table not found: {error_str}. "
                    "The query may reference a column that doesn't exist."
                )
            if "out of memory" in error_str.lower():
                raise ValueError(
                    "Query requires too much memory. Try adding a LIMIT or be more specific."
                )
            raise ValueError(f"Query execution failed: {error_str}")

        execution_time_ms = round((time.perf_counter() - start_time) * 1000)

        # Get total row count with shorter timeout
        try:
            total_count = await asyncio.wait_for(
                asyncio.to_thread(self._get_row_count, cleaned_sql),
                timeout=10,
            )
        except Exception:
            total_count = len(result["rows"])

        row_count = total_count if total_count is not None else len(result["rows"])
        truncated = len(result["rows"]) < row_count

        return {
            "columns": result["columns"],
            "rows": result["rows"],
            "row_count": row_count,
            "truncated": truncated,
            "execution_time_ms": execution_time_ms,
        }
