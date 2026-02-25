"""
DuckDB connection manager — singleton, thread-safe connection factory.

A single DuckDB connection is shared across the entire application lifetime.
The database file path is passed in explicitly (from config, resolved at startup)
to keep this module free of config-loading side-effects and easy to test.

See docs/DATA_MODEL.md for schema. See docs/TECHNICAL_STANDARDS.md §6.
"""

from __future__ import annotations

import threading
from pathlib import Path

import duckdb
from loguru import logger

from garminlens.exceptions import StorageError

_connection_lock = threading.Lock()
_connection_instance: duckdb.DuckDBPyConnection | None = None


def get_connection(db_path: Path) -> duckdb.DuckDBPyConnection:
    """
    Return the singleton DuckDB connection, creating it if necessary.

    Thread-safe: uses a module-level lock for the initial creation.
    After creation, DuckDB handles internal connection-level locking.

    Args:
        db_path: Absolute path to the garminlens.db file.
                 Parent directory must exist (created by startup routine).

    Returns:
        An open DuckDB connection instance.

    Raises:
        StorageError: If the database file cannot be opened or created.
    """
    global _connection_instance

    if _connection_instance is not None:
        return _connection_instance

    with _connection_lock:
        # Double-check after acquiring the lock (another thread may have created it)
        if _connection_instance is not None:
            return _connection_instance

        logger.info(f"Opening DuckDB database at {db_path}")
        try:
            db_path.parent.mkdir(parents=True, exist_ok=True)
            connection = duckdb.connect(str(db_path))
            _connection_instance = connection
            logger.debug("DuckDB connection established")
        except Exception as connection_error:
            raise StorageError(
                f"Failed to open DuckDB at {db_path}: {connection_error}"
            ) from connection_error

    return _connection_instance


def close_connection() -> None:
    """
    Close the singleton DuckDB connection.

    Called at application shutdown and in test teardown to ensure the DB file
    is released cleanly between tests.
    """
    global _connection_instance

    with _connection_lock:
        if _connection_instance is not None:
            try:
                _connection_instance.close()
                logger.debug("DuckDB connection closed")
            except Exception as close_error:
                logger.warning(f"Error closing DuckDB connection: {close_error}")
            finally:
                _connection_instance = None
