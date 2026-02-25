"""
Database schema migrator — applies pending SQL migration scripts atomically.

Migration files must be named vXXX.sql (e.g. v001.sql, v002.sql) in the
migrations directory. They are applied in version order; any already-applied
migrations (tracked in the schema_version table) are skipped.

Migration policy (from DATA_MODEL.md):
- Additive-only: add columns/tables, never DROP or RENAME.
- Each migration is wrapped in a transaction — failure rolls back completely.
- The schema_version table is bootstrapped on first run.

See docs/DATA_MODEL.md §schema-versioning.
See docs/TECHNICAL_STANDARDS.md §6 (Data & Schema Standards).
"""

from __future__ import annotations

import re
from pathlib import Path

import duckdb
from loguru import logger

from garminlens.exceptions import MigrationError

# Matches filenames like v001.sql, v042.sql — captures the version number.
_MIGRATION_FILENAME_RE = re.compile(r"^v(\d{3})\.sql$")

# Bootstrap DDL: creates schema_version if it doesn't exist yet (first run).
_BOOTSTRAP_DDL = """
CREATE TABLE IF NOT EXISTS schema_version (
    version     INTEGER     PRIMARY KEY,
    applied_at  TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    description TEXT        NOT NULL
);
"""


def _get_current_schema_version(connection: duckdb.DuckDBPyConnection) -> int:
    """Return the highest version number already applied, or 0 if none."""
    row = connection.execute(
        "SELECT COALESCE(MAX(version), 0) FROM schema_version"
    ).fetchone()
    return int(row[0]) if row else 0


def _discover_pending_migrations(
    migrations_dir: Path,
    current_version: int,
) -> list[tuple[int, Path]]:
    """
    Find all vXXX.sql files with version > current_version, sorted ascending.

    Args:
        migrations_dir: Directory containing vXXX.sql files.
        current_version: Highest already-applied version number.

    Returns:
        List of (version_number, file_path) tuples, sorted by version ascending.
    """
    pending: list[tuple[int, Path]] = []

    for sql_file in migrations_dir.glob("*.sql"):
        match = _MIGRATION_FILENAME_RE.match(sql_file.name)
        if match:
            version_number = int(match.group(1))
            if version_number > current_version:
                pending.append((version_number, sql_file))

    return sorted(pending, key=lambda item: item[0])


def apply_pending_migrations(
    connection: duckdb.DuckDBPyConnection,
    migrations_dir: Path,
) -> int:
    """
    Apply all pending SQL migration scripts from migrations_dir to the database.

    Each migration is applied atomically in its own transaction. If any migration
    fails, it is rolled back and MigrationError is raised — the DB is left in the
    last successful state.

    Args:
        connection: Open DuckDB connection.
        migrations_dir: Directory containing vXXX.sql files.

    Returns:
        Number of migrations applied (0 if already up-to-date).

    Raises:
        MigrationError: If the migrations directory is missing or a script fails.
    """
    if not migrations_dir.is_dir():
        raise MigrationError(
            f"Migrations directory not found: {migrations_dir}. "
            f"Check config/main.yaml#migrations_directory."
        )

    # Bootstrap schema_version table on first run (before any migrations)
    connection.execute(_BOOTSTRAP_DDL)

    current_version = _get_current_schema_version(connection)
    logger.info(f"Schema at version {current_version}")

    pending_migrations = _discover_pending_migrations(migrations_dir, current_version)

    if not pending_migrations:
        logger.info("Schema is up to date — no pending migrations")
        return 0

    logger.info(f"Applying {len(pending_migrations)} pending migration(s)")
    applied_count = 0
    last_applied_version = current_version

    for version_number, sql_file in pending_migrations:
        logger.info(f"Applying {sql_file.name}")
        try:
            sql_content = sql_file.read_text(encoding="utf-8")
            connection.execute("BEGIN TRANSACTION")
            connection.execute(sql_content)
            connection.execute("COMMIT")
            applied_count += 1
            last_applied_version = version_number
            logger.info(f"Migration {sql_file.name} applied successfully")
        except Exception as migration_error:
            try:
                connection.execute("ROLLBACK")
            except Exception as rollback_error:
                logger.error(f"Rollback also failed: {rollback_error}")
            raise MigrationError(
                f"Migration {sql_file.name} failed and was rolled back: {migration_error}"
            ) from migration_error

    logger.info(
        f"Applied {applied_count} migration(s). Schema now at version {last_applied_version}."
    )
    return applied_count
