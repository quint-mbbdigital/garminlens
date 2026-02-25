"""
ActivityModel — canonical representation of a single activity session.

Maps to the `activities` table (see docs/DATA_MODEL.md §1).
All timestamps are stored in UTC. All distances are in meters.
The `activity_type` field is the canonical key into config/activities.yaml.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, field_validator


class ActivityModel(BaseModel):
    """
    A single activity session (swim, run, bike, etc.).

    Maps to the `activities` table. The activity_type field must match a key
    in config/activities.yaml — this is validated at ingest time by the
    IngestPipeline against the loaded ConfigModel.

    See docs/DATA_MODEL.md §1 for full column documentation.
    """

    activity_id: str = Field(
        description="Garmin activity UUID or SHA-256-based hash of the FIT file."
    )
    activity_type: str = Field(
        description=(
            "Canonical activity type string from config/activities.yaml. "
            "E.g. 'swim', 'run'. Never hard-coded — always config-driven."
        )
    )
    start_ts: datetime = Field(description="UTC start timestamp.")
    end_ts: datetime | None = Field(default=None, description="UTC end timestamp.")
    duration_seconds: int | None = Field(
        default=None,
        ge=0,
        description="Total elapsed time in seconds.",
    )
    distance_m: float | None = Field(
        default=None,
        ge=0.0,
        description="Total distance in meters (SI canonical unit).",
    )
    device_id: str | None = Field(
        default=None,
        description="Watch serial number or firmware string from FIT file_id message.",
    )
    raw_fit_hash: str = Field(
        description="SHA-256 hex digest of the original .fit file. Used for deduplication."
    )
    ingested_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when this record was created or last updated.",
    )
    schema_version: int = Field(
        default=1,
        description="Data model version number at the time of ingest.",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Flexible JSON metadata column. Contains: pool_length_m, pool_confidence, "
            "quality_flags (list[str]), device_firmware, timezone, and any extra FIT fields."
        ),
    )

    @field_validator("start_ts", "end_ts", mode="before")
    @classmethod
    def ensure_utc(cls, value: datetime | None) -> datetime | None:
        """Ensure all timestamps are UTC-aware."""
        if value is None:
            return None
        if isinstance(value, datetime) and value.tzinfo is None:
            # Naive datetime — assume UTC per TECHNICAL_STANDARDS.md §6
            return value.replace(tzinfo=timezone.utc)
        return value

    @field_validator("raw_fit_hash")
    @classmethod
    def validate_hash_format(cls, value: str) -> str:
        """Ensure the hash looks like a valid SHA-256 hex digest."""
        if len(value) != 64 or not all(c in "0123456789abcdefABCDEF" for c in value):
            raise ValueError(
                f"raw_fit_hash must be a 64-character SHA-256 hex digest, got {value!r}"
            )
        return value.lower()
