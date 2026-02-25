"""
IngestResultModel — result summary returned after a single FIT file ingest.

Returned by IngestPipeline.ingest_file() and by POST /ingest API endpoint.
See docs/INGESTION.md for the full pipeline description.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class IngestStatus(str, Enum):
    """
    Possible outcomes of ingesting a single FIT file.

    INGESTED:    New activity, all data written to DB and raw vault.
    DUPLICATE:   Identical SHA-256 hash already in DB — no-op (idempotent).
    UPSERTED:    Same hash exists but metadata was refreshed (e.g. re-ingest flag).
    QUARANTINED: File failed hard quality checks; moved to data/quarantine/.
    """

    INGESTED = "ingested"
    DUPLICATE = "duplicate"
    UPSERTED = "upserted"
    QUARANTINED = "quarantined"


class IngestResultModel(BaseModel):
    """
    Summary of a single FIT file ingest operation.

    Returned by IngestPipeline and the POST /ingest endpoint.
    Soft quality flags (non-fatal issues) are listed in quality_flags.
    A QUARANTINED status means hard quality checks failed.

    See docs/INGESTION.md, docs/QUALITY_AND_NORMALIZATION.md.
    """

    activity_id: str | None = Field(
        default=None,
        description=(
            "Assigned activity ID after ingest. "
            "None if status is QUARANTINED (no DB row created)."
        ),
    )
    source_path: str = Field(
        description="Original file path or upload filename (for logging/display)."
    )
    status: IngestStatus = Field(
        description="Outcome of the ingest operation."
    )
    quality_flags: list[str] = Field(
        default_factory=list,
        description=(
            "Soft quality issues detected during ingest. "
            "These do not prevent ingest but are shown in the data health dashboard. "
            "Keys match config/heuristics/quality_checks.yaml#soft_flags."
        ),
    )
    elapsed_seconds: float = Field(
        description="Wall-clock time for the full ingest pipeline in seconds."
    )
    message: str | None = Field(
        default=None,
        description=(
            "Human-readable status detail. Populated on errors or for DUPLICATE status."
        ),
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Extra context from the ingest: raw_fit_hash, detected pool_length_m, "
            "pool_confidence, activity_type, device_id."
        ),
    )
