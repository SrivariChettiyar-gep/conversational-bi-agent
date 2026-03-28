"""Singleton DuckDB connection manager. Opens in read-only mode."""

from __future__ import annotations

import tempfile
import threading

import duckdb
from loguru import logger

from app.config import settings


class ConnectionManager:
    """Thread-safe singleton for the read-only DuckDB connection."""

    _instance: ConnectionManager | None = None
    _lock = threading.Lock()

    def __init__(self) -> None:
        self._conn: duckdb.DuckDBPyConnection | None = None

    @classmethod
    def get_instance(cls) -> ConnectionManager:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def open(self, db_path: str | None = None) -> None:
        """Open a read-only connection to the DuckDB database."""
        path = db_path or settings.db_path
        logger.info("Opening DuckDB connection (read_only) at {}", path)
        self._conn = duckdb.connect(
            path,
            read_only=True,
            config={
                "threads": str(settings.db_threads),
                "memory_limit": settings.db_memory_limit,
                "temp_directory": tempfile.gettempdir(),
                "allow_unsigned_extensions": "false",
                "autoinstall_known_extensions": "false",
                "autoload_known_extensions": "false",
            },
        )
        logger.info("DuckDB opened in READ-ONLY mode: {}", path)

    def get_connection(self) -> duckdb.DuckDBPyConnection:
        """Return the shared read-only connection."""
        if self._conn is None:
            raise RuntimeError("Database connection not initialized. Call open() first.")
        return self._conn

    def get_cursor(self) -> duckdb.DuckDBPyConnection:
        """Return a cursor from the shared connection (for per-request use)."""
        return self.get_connection().cursor()

    def close(self) -> None:
        """Gracefully close the connection."""
        if self._conn is not None:
            logger.info("Closing DuckDB connection")
            self._conn.close()
            self._conn = None


def get_connection() -> duckdb.DuckDBPyConnection:
    """Convenience function to get the shared connection."""
    return ConnectionManager.get_instance().get_connection()


def get_cursor() -> duckdb.DuckDBPyConnection:
    """Convenience function to get a cursor."""
    return ConnectionManager.get_instance().get_cursor()
