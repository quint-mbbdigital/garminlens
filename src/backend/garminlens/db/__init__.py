"""
Database package for GarminLens.

Public API:
    get_connection(db_path) -> duckdb.DuckDBPyConnection
    close_connection()
    apply_pending_migrations(connection, migrations_dir) -> int

See docs/DATA_MODEL.md for table schemas.
See docs/TECHNICAL_STANDARDS.md §6 for data standards.
"""

from garminlens.db.connection import close_connection, get_connection
from garminlens.db.migrator import apply_pending_migrations

__all__ = ["get_connection", "close_connection", "apply_pending_migrations"]
