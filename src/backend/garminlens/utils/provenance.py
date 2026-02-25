"""
Provenance tracking utilities for GarminLens.

Every derived metric value (pace, SWOLF, DPS, etc.) carries a provenance record
that traces the computation back to raw FIT fields and config formulas.
This powers the "Explain this number" tooltip in the UI.

The ProvenanceModel is defined in garminlens.models.length to keep all models
together. This module provides factory functions to build and serialize them.

See docs/DATA_FLOW.md §data-provenance-flow.
See docs/VISUALIZATIONS.md §detail-ergonomics (provenance tooltips).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from garminlens.models.length import ProvenanceModel


def build_provenance(
    source_fields: list[str],
    transforms: list[str],
    config_version: str,
) -> ProvenanceModel:
    """
    Construct a ProvenanceModel for a computed metric or length field.

    Called by MetricEngine after computing each derived value.

    Args:
        source_fields: Raw FIT column names used as inputs (e.g. ["time_seconds", "stroke_count"]).
        transforms: Ordered transform names applied (e.g. ["swolf_formula_v1"]).
        config_version: The config_version from config/main.yaml at computation time.

    Returns:
        A ProvenanceModel ready to be serialized into the provenance JSON column.

    Example:
        provenance = build_provenance(
            source_fields=["time_seconds", "stroke_count"],
            transforms=["swolf_classic_v1"],
            config_version="1.0",
        )
    """
    return ProvenanceModel(
        source_fields=source_fields,
        transforms=transforms,
        config_version=config_version,
        computed_at=datetime.now(timezone.utc).isoformat(),
    )


def serialize_provenance(provenance: ProvenanceModel) -> dict[str, Any]:
    """
    Serialize a ProvenanceModel to a plain dict for JSON storage.

    Used when writing to the provenance column in lengths_swim or computed_metrics.

    Args:
        provenance: ProvenanceModel instance to serialize.

    Returns:
        Dict suitable for JSON serialization in DuckDB.
    """
    return provenance.model_dump()


def deserialize_provenance(data: dict[str, Any] | None) -> ProvenanceModel | None:
    """
    Deserialize a provenance dict (from DuckDB JSON column) to a ProvenanceModel.

    Args:
        data: Raw dict from DuckDB JSON column, or None if column is NULL.

    Returns:
        ProvenanceModel instance, or None if data is None.
    """
    if data is None:
        return None
    return ProvenanceModel(**data)


def build_passthrough_provenance(
    source_fields: list[str],
    config_version: str,
) -> ProvenanceModel:
    """
    Build provenance for a field that is passed through directly from FIT data
    without any transformation (e.g. raw stroke_count from the device).

    Args:
        source_fields: The raw FIT field(s) used as-is.
        config_version: The config_version from config/main.yaml.

    Returns:
        ProvenanceModel with a single "passthrough" transform.
    """
    return build_provenance(
        source_fields=source_fields,
        transforms=["passthrough_no_transform"],
        config_version=config_version,
    )
