"""
MetricValueModel — computed metric cache record.

Maps to the `computed_metrics` table (see docs/DATA_MODEL.md §5).
One row per (activity_id, metric_id) pair.

Populated by MetricEngine (Phase 4) after every ingest.
metric_id values are defined in config/metrics/*.yaml — never hard-coded.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class MetricValueModel(BaseModel):
    """
    A single computed metric value for an activity.

    Maps to a row in the `computed_metrics` table.
    See docs/DATA_MODEL.md §5, docs/METRICS.md.

    value holds scalar numeric results.
    value_json holds complex results (e.g. stroke_mix dict, HR zone breakdown).
    """

    activity_id: str = Field(description="FK → activities.activity_id.")
    metric_id: str = Field(
        description=(
            "Metric identifier from config/metrics/*.yaml. "
            "E.g. 'swolf', 'rest_creep_seconds', 'stroke_mix_pct'."
        )
    )
    value: float | None = Field(
        default=None,
        description="Scalar computed value. None for complex (JSON) metrics.",
    )
    value_json: dict[str, Any] | list[Any] | None = Field(
        default=None,
        description=(
            "Non-scalar computed value (dict or list). "
            "Used for stroke_mix_pct, HR zone breakdown, etc."
        ),
    )
    category: str = Field(
        description="Metric granularity: 'session', 'set', or 'length'."
    )
    computed_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when this value was computed.",
    )
    provenance: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Transform chain used to compute this value. "
            "Contains source_fields, transforms, and config_version. "
            "Rendered as a tooltip in the UI."
        ),
    )

    @property
    def id(self) -> str:
        """Composite primary key matching the `id` column in computed_metrics."""
        return f"{self.activity_id}_{self.metric_id}"
