"""
Post-ingest hooks for GarminLens.

Runs immediately after a successful activity ingest. Responsibilities:
1. Invalidate the computed cache (computed_metrics + sets_{activity_type})
2. Emit a structured Loguru event for monitoring and debugging
3. Prepare the activity for MetricEngine + ReconstructionEngine (Phase 4 calls)

These hooks are intentionally lightweight — heavy computation (metrics, sets)
is triggered by the orchestrator in Phase 8, not here.

See docs/DATA_FLOW.md §step-7 (post-ingest hooks).
See docs/INGESTION.md §post-ingest-hooks.
"""

from __future__ import annotations

import duckdb
from loguru import logger

from garminlens.config.models import ConfigModel
from garminlens.exceptions import StorageError
from garminlens.models.ingest import IngestStatus


class PostIngestHooks:
    """
    Executes post-ingest actions after an activity is written to the database.

    Usage:
        hooks = PostIngestHooks(connection, config)
        hooks.invalidate_cache(activity_id, activity_type)
        hooks.emit_ingest_event(activity_id, status, elapsed_seconds)
    """

    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
        config: ConfigModel,
    ) -> None:
        """
        Args:
            connection: Open DuckDB connection.
            config: Loaded ConfigModel (used to resolve set table names).
        """
        self._conn = connection
        self._config = config

    def invalidate_cache(
        self,
        activity_id: str,
        activity_type: str,
    ) -> None:
        """
        Delete all derived rows for this activity_id from computed caches.

        Deletes from:
          - computed_metrics (keyed by activity_id)
          - sets_{activity_type} (keyed by activity_id, table name from config)

        Called before re-running MetricEngine and ReconstructionEngine so that
        stale computed data is never left in the DB.

        Args:
            activity_id: The activity to invalidate.
            activity_type: The activity type (e.g. "swim") — used to resolve set table name.

        Raises:
            StorageError: If a database delete fails.
        """
        try:
            deleted_metrics = self._conn.execute(
                "DELETE FROM computed_metrics WHERE activity_id = ?",
                [activity_id],
            ).rowcount
            logger.debug(
                f"Invalidated {deleted_metrics} computed_metrics rows "
                f"for activity_id={activity_id}"
            )
        except Exception as db_error:
            raise StorageError(
                f"Failed to invalidate computed_metrics for {activity_id}: {db_error}"
            ) from db_error

        # Invalidate sets table if this activity type has one configured
        activity_config = self._config.activities.activities.get(activity_type)
        if activity_config is not None and activity_config.set_table:
            set_table = activity_config.set_table
            try:
                deleted_sets = self._conn.execute(
                    f"DELETE FROM {set_table} WHERE activity_id = ?",
                    [activity_id],
                ).rowcount
                logger.debug(
                    f"Invalidated {deleted_sets} {set_table} rows "
                    f"for activity_id={activity_id}"
                )
            except Exception as db_error:
                raise StorageError(
                    f"Failed to invalidate {set_table} for {activity_id}: {db_error}"
                ) from db_error

    def emit_ingest_event(
        self,
        activity_id: str,
        status: IngestStatus,
        elapsed_seconds: float = 0.0,
        quality_flags: list[str] | None = None,
    ) -> None:
        """
        Emit a structured Loguru log event for the completed ingest.

        Fields are bound to the log record for structured JSON log aggregation.
        In console mode, they appear in the message string.

        Args:
            activity_id: The activity that was ingested.
            status: Outcome of the ingest operation.
            elapsed_seconds: Wall-clock time for the full pipeline.
            quality_flags: Soft quality flags collected during ingest.
        """
        flags = quality_flags or []
        flag_str = f", flags={flags}" if flags else ""

        logger.bind(
            activity_id=activity_id,
            ingest_status=status.value,
            elapsed_seconds=round(elapsed_seconds, 3),
            quality_flag_count=len(flags),
        ).info(
            f"Ingest complete: activity_id={activity_id} "
            f"status={status.value} "
            f"elapsed={elapsed_seconds:.2f}s"
            f"{flag_str}"
        )
