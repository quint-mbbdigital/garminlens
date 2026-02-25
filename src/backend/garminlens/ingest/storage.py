"""
Ingestion storage layer for GarminLens.

Writes normalised activity data to DuckDB tables and copies the raw .fit file
to data/raw_vault/. All writes are idempotent (INSERT OR REPLACE).

Tables written:
  activities        — one row per activity session
  lengths_swim      — one row per length (table name from config/activities.yaml)
  hr_samples        — one row per HR record
  raw_vault_index   — one row per stored .fit file

Raw vault: copies original .fit to data/raw_vault/{activity_id}.fit.

See docs/DATA_MODEL.md §1,2,3,6 for column definitions.
See docs/INGESTION.md §storage.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import duckdb
from loguru import logger

from garminlens.config.models import ConfigModel
from garminlens.exceptions import StorageError
from garminlens.models.activity import ActivityModel
from garminlens.models.length import LengthModel


class IngestStorage:
    """
    Writes normalised activity data to DuckDB and the raw vault filesystem.

    Instantiate once and pass to IngestPipeline.

    Usage:
        storage = IngestStorage(connection, config, raw_vault_dir)
        storage.store_activity(activity)
        storage.store_lengths(lengths, activity_type)
        storage.store_hr_samples(hr_samples)
        storage.store_raw_vault(fit_path, activity_id, raw_fit_hash)
    """

    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
        config: ConfigModel,
        raw_vault_dir: Path,
    ) -> None:
        """
        Args:
            connection: Open DuckDB connection.
            config: Loaded ConfigModel (used to resolve table names from activities.yaml).
            raw_vault_dir: Filesystem directory where .fit blobs are stored.
        """
        self._conn = connection
        self._config = config
        self._raw_vault_dir = raw_vault_dir
        self._raw_vault_dir.mkdir(parents=True, exist_ok=True)

    # ── Activity ──────────────────────────────────────────────────────────────

    def store_activity(self, activity: ActivityModel) -> None:
        """
        Upsert a single activity row into the `activities` table.

        Uses INSERT OR REPLACE so re-ingest of the same activity_id
        refreshes ingested_at and metadata without creating duplicates.

        Args:
            activity: Fully populated ActivityModel.

        Raises:
            StorageError: If the database write fails.
        """
        try:
            self._conn.execute(
                """
                INSERT INTO activities
                    (activity_id, activity_type, start_ts, end_ts, duration_seconds,
                     distance_m, device_id, raw_fit_hash, ingested_at, schema_version,
                     metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (activity_id) DO UPDATE SET
                    end_ts           = EXCLUDED.end_ts,
                    duration_seconds = EXCLUDED.duration_seconds,
                    distance_m       = EXCLUDED.distance_m,
                    device_id        = EXCLUDED.device_id,
                    ingested_at      = EXCLUDED.ingested_at,
                    schema_version   = EXCLUDED.schema_version,
                    metadata         = EXCLUDED.metadata
                """,
                [
                    activity.activity_id,
                    activity.activity_type,
                    activity.start_ts,
                    activity.end_ts,
                    activity.duration_seconds,
                    activity.distance_m,
                    activity.device_id,
                    activity.raw_fit_hash,
                    activity.ingested_at,
                    activity.schema_version,
                    json.dumps(activity.metadata),
                ],
            )
            logger.debug(f"Stored activity row: activity_id={activity.activity_id}")
        except Exception as db_error:
            raise StorageError(
                f"Failed to store activity {activity.activity_id}: {db_error}"
            ) from db_error

    # ── Lengths ───────────────────────────────────────────────────────────────

    def store_lengths(
        self,
        lengths: list[LengthModel],
        activity_type: str,
    ) -> None:
        """
        Bulk upsert length rows into the appropriate `lengths_{activity_type}` table.

        Table name is resolved from config/activities.yaml#length_table.
        Uses executemany for performance (single round-trip for all rows).

        Args:
            lengths: List of LengthModel instances.
            activity_type: The canonical activity type string (e.g. "swim").

        Raises:
            StorageError: If the activity type is not configured or the write fails.
        """
        if not lengths:
            return

        activity_config = self._config.activities.activities.get(activity_type)
        if activity_config is None:
            raise StorageError(
                f"Cannot store lengths: activity_type '{activity_type}' not defined "
                f"in config/activities.yaml."
            )

        if not activity_config.supports_lengths:
            logger.debug(
                f"Activity type '{activity_type}' does not support lengths (skipping)"
            )
            return

        table_name = activity_config.length_table

        rows = [
            [
                length.length_id,
                length.activity_id,
                length.length_number,
                length.is_active,
                length.stroke_type,
                length.distance_m,
                length.time_seconds,
                length.stroke_count,
                length.pace_seconds_per_100m,   # None until MetricEngine runs
                length.swolf,                   # None until MetricEngine runs
                length.dps_m,                   # None until MetricEngine runs
                length.hr_avg_bpm,
                length.cadence,
                json.dumps(length.raw_fields),
                json.dumps(length.provenance.model_dump() if length.provenance else None),
            ]
            for length in lengths
        ]

        try:
            self._conn.executemany(
                f"""
                INSERT INTO {table_name}
                    (length_id, activity_id, length_number, is_active, stroke_type,
                     distance_m, time_seconds, stroke_count, pace_seconds_per_100m,
                     swolf, dps_m, hr_avg_bpm, cadence, raw_fields, provenance)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (length_id) DO UPDATE SET
                    distance_m            = EXCLUDED.distance_m,
                    time_seconds          = EXCLUDED.time_seconds,
                    stroke_count          = EXCLUDED.stroke_count,
                    pace_seconds_per_100m = EXCLUDED.pace_seconds_per_100m,
                    swolf                 = EXCLUDED.swolf,
                    dps_m                 = EXCLUDED.dps_m,
                    hr_avg_bpm            = EXCLUDED.hr_avg_bpm,
                    cadence               = EXCLUDED.cadence,
                    raw_fields            = EXCLUDED.raw_fields,
                    provenance            = EXCLUDED.provenance
                """,
                rows,
            )
            logger.debug(
                f"Stored {len(lengths)} length rows in {table_name} "
                f"(activity_id={lengths[0].activity_id})"
            )
        except Exception as db_error:
            raise StorageError(
                f"Failed to store {len(lengths)} lengths in {table_name}: {db_error}"
            ) from db_error

    # ── HR samples ────────────────────────────────────────────────────────────

    def store_hr_samples(self, hr_samples: list[dict[str, Any]]) -> None:
        """
        Bulk upsert HR sample rows into the `hr_samples` table.

        Args:
            hr_samples: List of dicts from Normalizer._build_hr_samples().
                        Keys: sample_id, activity_id, timestamp, hr_bpm,
                              position_lat, position_lon.

        Raises:
            StorageError: If the database write fails.
        """
        if not hr_samples:
            return

        rows = [
            [
                sample["sample_id"],
                sample["activity_id"],
                sample["timestamp"],
                sample["hr_bpm"],
                sample.get("position_lat"),
                sample.get("position_lon"),
            ]
            for sample in hr_samples
        ]

        try:
            self._conn.executemany(
                """
                INSERT INTO hr_samples
                    (sample_id, activity_id, timestamp, hr_bpm, position_lat, position_lon)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (sample_id) DO UPDATE SET
                    hr_bpm       = EXCLUDED.hr_bpm,
                    position_lat = EXCLUDED.position_lat,
                    position_lon = EXCLUDED.position_lon
                """,
                rows,
            )
            logger.debug(
                f"Stored {len(hr_samples)} HR samples "
                f"(activity_id={hr_samples[0]['activity_id']})"
            )
        except Exception as db_error:
            raise StorageError(
                f"Failed to store {len(hr_samples)} HR samples: {db_error}"
            ) from db_error

    # ── Raw vault ─────────────────────────────────────────────────────────────

    def store_raw_vault(
        self,
        fit_path: Path,
        activity_id: str,
        raw_fit_hash: str,
    ) -> Path:
        """
        Copy the original .fit file to the raw vault and register it.

        Destination: {raw_vault_dir}/{activity_id}.fit
        The original file is preserved — this is a copy, not a move.

        Args:
            fit_path: Source path to the .fit file (may be in a temp dir).
            activity_id: The assigned activity_id (used as the vault filename).
            raw_fit_hash: SHA-256 hash for the registry row.

        Returns:
            Path to the stored vault file.

        Raises:
            StorageError: If the file copy or DB registry write fails.
        """
        vault_path = self._raw_vault_dir / f"{activity_id}.fit"

        # Copy file (idempotent — overwrites on re-ingest)
        try:
            shutil.copy2(str(fit_path), str(vault_path))
            file_size = vault_path.stat().st_size
            logger.debug(f"Copied FIT to vault: {vault_path} ({file_size:,} bytes)")
        except OSError as copy_error:
            raise StorageError(
                f"Failed to copy {fit_path} to raw vault at {vault_path}: {copy_error}"
            ) from copy_error

        # Register in raw_vault_index
        try:
            self._conn.execute(
                """
                INSERT INTO raw_vault_index
                    (activity_id, file_path, file_size_bytes, raw_fit_hash, stored_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (activity_id) DO UPDATE SET
                    file_path       = EXCLUDED.file_path,
                    file_size_bytes = EXCLUDED.file_size_bytes,
                    raw_fit_hash    = EXCLUDED.raw_fit_hash,
                    stored_at       = EXCLUDED.stored_at
                """,
                [
                    activity_id,
                    str(vault_path),
                    file_size,
                    raw_fit_hash,
                    datetime.now().astimezone(),
                ],
            )
        except Exception as db_error:
            raise StorageError(
                f"Failed to register {activity_id} in raw_vault_index: {db_error}"
            ) from db_error

        return vault_path
