"""
GarminLens custom exception hierarchy.

All application-specific exceptions inherit from GarminLensError.
Never use bare `except:` — catch the most specific type that applies.
See docs/TECHNICAL_STANDARDS.md §3 (Error Handling).
"""


class GarminLensError(Exception):
    """Base exception for all GarminLens errors."""


# ── Configuration ──────────────────────────────────────────────────────────────


class ConfigError(GarminLensError):
    """
    Raised when configuration is invalid, missing, or fails Pydantic validation.

    Possible causes:
    - Required YAML file not found in config/
    - YAML file is malformed (bad syntax)
    - Pydantic validation fails (wrong type, missing required field)
    - Cross-reference integrity error (e.g. metric references unknown source field)
    """


# ── Ingestion ──────────────────────────────────────────────────────────────────


class IngestError(GarminLensError):
    """
    Raised when a file ingestion fails irrecoverably.

    Wraps more specific errors (ParseError, QualityGateError) for caller convenience.
    """


class ParseError(IngestError):
    """
    Raised when a FIT or ZIP file cannot be parsed.

    Possible causes:
    - Corrupt FIT file (invalid magic bytes or truncated data)
    - Unsupported FIT version
    - ZIP file contains no valid .fit files
    """


class DuplicateActivityError(IngestError):
    """
    Raised when an exact duplicate FIT file is detected (same SHA-256 hash).

    Not a true error — callers should handle this and return status=DUPLICATE.
    """

    def __init__(self, raw_fit_hash: str, existing_activity_id: str) -> None:
        self.raw_fit_hash = raw_fit_hash
        self.existing_activity_id = existing_activity_id
        super().__init__(
            f"Duplicate FIT file (hash={raw_fit_hash[:12]}…) already ingested "
            f"as activity_id={existing_activity_id}"
        )


class QualityGateError(IngestError):
    """
    Raised when an activity fails hard quality checks (physically impossible values).

    The activity will be moved to data/quarantine/.
    Soft quality flags do NOT raise this — they are stored in metadata.
    """

    def __init__(self, reason: str, activity_id: str | None = None) -> None:
        self.reason = reason
        self.activity_id = activity_id
        super().__init__(f"Hard quality check failed: {reason}")


# ── Storage / Database ─────────────────────────────────────────────────────────


class MigrationError(GarminLensError):
    """
    Raised when a database schema migration fails.

    Possible causes:
    - SQL syntax error in a migration script
    - Migration script not found
    - Transaction rollback failure
    """


class StorageError(GarminLensError):
    """
    Raised when a database read or write operation fails.

    Possible causes:
    - DuckDB file locked (another process)
    - Disk full
    - Constraint violation on write
    """


# ── Metric & Reconstruction Engines ───────────────────────────────────────────


class MetricComputationError(GarminLensError):
    """
    Raised when metric computation fails.

    Possible causes:
    - Invalid formula string in config/metrics/*.yaml
    - Missing required source field in lengths data
    - Polars expression evaluation error
    - Registered UDF not found (custom:* formula)
    """


class ReconstructionError(GarminLensError):
    """
    Raised when set reconstruction fails for an activity.

    Possible causes:
    - No active lengths found for activity
    - Config heuristics produce contradictory rules
    """


# ── Export ────────────────────────────────────────────────────────────────────


class ExportError(GarminLensError):
    """
    Raised when an activity export (CSV, Markdown, HTML) fails.

    Possible causes:
    - Output path not writable
    - Activity not found in DB
    """
