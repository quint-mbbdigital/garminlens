"""
LengthModel and ProvenanceModel — per-length fact records.

Maps to `lengths_{activity_type}` tables (e.g. lengths_swim).
See docs/DATA_MODEL.md §2 for column definitions.

The provenance field carries the full transformation chain for every derived
value (pace, swolf, dps_m) — used for UI tooltips ("Explain this number").
See docs/DATA_FLOW.md §data-provenance-flow.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator


class ProvenanceModel(BaseModel):
    """
    Tracks how a derived metric value was computed.

    Stored as JSON in the provenance column of lengths_swim and computed_metrics.
    Rendered as a hover tooltip in the UI ("SWOLF = time_seconds + stroke_count
    | config/metrics/swim.yaml | v1.0").

    See docs/DATA_FLOW.md §data-provenance-flow.
    """

    source_fields: list[str] = Field(
        description="Raw FIT column names that were inputs to the computation."
    )
    transforms: list[str] = Field(
        description="Ordered list of transform names applied (e.g. 'swolf_formula_v1')."
    )
    config_version: str = Field(
        description="config/main.yaml#config_version at time of computation."
    )
    computed_at: str = Field(
        description="ISO-8601 UTC timestamp string when computation ran."
    )


class LengthModel(BaseModel):
    """
    Per-length fact record for any activity that supports lengths.

    Maps to `lengths_{activity_type}` (e.g. lengths_swim).
    See docs/DATA_MODEL.md §2.

    Derived fields (pace_seconds_per_100m, swolf, dps_m) are computed by the
    MetricEngine from config/metrics/swim.yaml formulas — never computed here.
    stroke_type values must match keys in config/ui/tokens.yaml.
    """

    length_id: str = Field(
        description="Primary key: '{activity_id}_{length_number}'."
    )
    activity_id: str = Field(
        description="FK → activities.activity_id."
    )
    length_number: int = Field(
        ge=1,
        description="1-based index of this length within the activity.",
    )
    is_active: bool = Field(
        description="True = swimming length; False = rest or push-off.",
    )
    stroke_type: str | None = Field(
        default=None,
        description=(
            "Stroke type string from config/ui/tokens.yaml. "
            "E.g. 'freestyle', 'breaststroke'. None if device did not report."
        ),
    )
    distance_m: float | None = Field(
        default=None,
        ge=0.0,
        description="Pool length in meters (canonical SI). Usually 25.0 or 50.0.",
    )
    time_seconds: float | None = Field(
        default=None,
        ge=0.0,
        description="Duration of this length in seconds.",
    )
    stroke_count: int | None = Field(
        default=None,
        ge=0,
        description="Number of strokes detected by the watch.",
    )
    # ── Derived metrics (written by MetricEngine, not by parser) ──────────────
    pace_seconds_per_100m: float | None = Field(
        default=None,
        description="Derived: time_seconds / distance_m * 100. From config/metrics/swim.yaml.",
    )
    swolf: float | None = Field(
        default=None,
        description="Derived: time_seconds + stroke_count. From config/metrics/swim.yaml.",
    )
    dps_m: float | None = Field(
        default=None,
        description="Derived: distance_m / stroke_count. From config/metrics/swim.yaml.",
    )
    hr_avg_bpm: float | None = Field(
        default=None,
        description="Average heart rate during this length. None if no HR sensor.",
    )
    cadence: float | None = Field(
        default=None,
        description="Stroke rate in strokes/min. None if device did not report.",
    )
    # ── Audit columns ─────────────────────────────────────────────────────────
    raw_fields: dict[str, Any] = Field(
        default_factory=dict,
        description="All original FIT fields for this length message (for forensics).",
    )
    provenance: ProvenanceModel | None = Field(
        default=None,
        description="Transformation chain for all derived fields (for UI tooltips).",
    )

    @field_validator("length_id")
    @classmethod
    def validate_length_id_format(cls, value: str) -> str:
        """Ensure length_id follows the {activity_id}_{length_number} convention."""
        if "_" not in value:
            raise ValueError(
                f"length_id must be in format '{{activity_id}}_{{length_number}}', got {value!r}"
            )
        return value
