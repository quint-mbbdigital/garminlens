"""
SetModel — reconstructed set/interval record.

Maps to `sets_{activity_type}` tables (e.g. sets_swim).
See docs/DATA_MODEL.md §4.

Sets are populated by the ReconstructionEngine (Phase 4) after every ingest.
Label values ('warmup', 'main', 'drill', 'sprint', 'cooldown') are entirely
config-driven via config/heuristics/set_reconstruction.yaml#labeling_rules.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator


class SetModel(BaseModel):
    """
    A reconstructed training set within an activity.

    Maps to `sets_{activity_type}` (e.g. sets_swim).
    See docs/DATA_MODEL.md §4.

    Labels and stroke_mix keys come from config — never hard-coded.
    """

    set_id: str = Field(
        description="Primary key: '{activity_id}_{set_number}'."
    )
    activity_id: str = Field(
        description="FK → activities.activity_id."
    )
    set_number: int = Field(
        ge=1,
        description="1-based index of this set within the activity.",
    )
    label: str = Field(
        description=(
            "Config-driven set label from config/heuristics/set_reconstruction.yaml. "
            "E.g. 'warmup', 'main', 'drill', 'sprint', 'cooldown'."
        )
    )
    length_count: int = Field(
        ge=0,
        description="Number of active (is_active=True) lengths in this set.",
    )
    total_distance_m: float = Field(
        ge=0.0,
        description="Total swimming distance for this set in meters.",
    )
    total_time_seconds: float = Field(
        ge=0.0,
        description="Total elapsed time (including intra-set rests) in seconds.",
    )
    rest_seconds: float = Field(
        default=0.0,
        ge=0.0,
        description="Rest time between this set and the next (0 for last set).",
    )
    avg_pace: float | None = Field(
        default=None,
        description="Average pace across active lengths in seconds/100m.",
    )
    avg_swolf: float | None = Field(
        default=None,
        description="Median SWOLF score across active lengths in this set.",
    )
    stroke_mix: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Percentage of distance by stroke type. "
            "Keys are stroke type strings from config/ui/tokens.yaml. "
            "E.g. {'freestyle': 80.5, 'breaststroke': 19.5}."
        ),
    )

    @field_validator("set_id")
    @classmethod
    def validate_set_id_format(cls, value: str) -> str:
        """Ensure set_id follows the {activity_id}_{set_number} convention."""
        if "_" not in value:
            raise ValueError(
                f"set_id must be in format '{{activity_id}}_{{set_number}}', got {value!r}"
            )
        return value
