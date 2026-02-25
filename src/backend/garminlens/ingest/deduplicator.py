"""
Deduplication logic for GarminLens ingestion.

Uses the SHA-256 hash of the raw .fit file bytes as the canonical dedupe key.
The hash is stored in activities.raw_fit_hash and indexed for fast lookups.

See docs/INGESTION.md §deduplication.
See docs/DATA_MODEL.md §1 (raw_fit_hash column and unique index).
"""

from __future__ import annotations

from enum import Enum

import duckdb
from loguru import logger

from garminlens.exceptions import DuplicateActivityError


class DuplicateStatus(str, Enum):
    """
    Result of a deduplication check against the activities table.

    NEW:       Hash not found — proceed with full ingest.
    DUPLICATE: Identical hash found — skip (idempotent re-ingest).
    """

    NEW = "new"
    DUPLICATE = "duplicate"


class Deduplicator:
    """
    Checks whether a FIT file (by its SHA-256 hash) has already been ingested.

    Queries the `activities` table's raw_fit_hash unique index for fast O(1) lookup.

    Usage:
        dedup = Deduplicator(connection)
        status, existing_id = dedup.check(raw_fit_hash)
        if status == DuplicateStatus.DUPLICATE:
            ...
    """

    def __init__(self, connection: duckdb.DuckDBPyConnection) -> None:
        """
        Args:
            connection: Open DuckDB connection to the garminlens.db.
        """
        self._conn = connection

    def check(
        self,
        raw_fit_hash: str,
    ) -> tuple[DuplicateStatus, str | None]:
        """
        Check if a FIT file hash already exists in the activities table.

        Args:
            raw_fit_hash: SHA-256 hex digest of the .fit file bytes.

        Returns:
            Tuple of (DuplicateStatus, existing_activity_id or None).
            existing_activity_id is non-None only when status is DUPLICATE.
        """
        row = self._conn.execute(
            "SELECT activity_id FROM activities WHERE raw_fit_hash = ?",
            [raw_fit_hash],
        ).fetchone()

        if row is not None:
            existing_activity_id: str = row[0]
            logger.info(
                f"Duplicate FIT file detected: hash={raw_fit_hash[:12]}… "
                f"matches existing activity_id={existing_activity_id}"
            )
            return DuplicateStatus.DUPLICATE, existing_activity_id

        logger.debug(f"Hash {raw_fit_hash[:12]}… is new — proceeding with ingest")
        return DuplicateStatus.NEW, None

    def check_or_raise(self, raw_fit_hash: str) -> None:
        """
        Check for a duplicate and raise DuplicateActivityError if found.

        Convenience method for callers that want exception-based flow control
        instead of status enum checking.

        Args:
            raw_fit_hash: SHA-256 hex digest of the .fit file bytes.

        Raises:
            DuplicateActivityError: If an activity with this hash already exists.
        """
        status, existing_id = self.check(raw_fit_hash)
        if status == DuplicateStatus.DUPLICATE and existing_id is not None:
            raise DuplicateActivityError(
                raw_fit_hash=raw_fit_hash,
                existing_activity_id=existing_id,
            )
