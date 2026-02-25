"""
Pydantic v2 data models for GarminLens database records.

These models represent rows in the DuckDB tables and are used by:
- Ingestion pipeline (writing to DB)
- API layer (serializing responses)
- CLI (formatting output)

They are separate from config models (garminlens.config.models).

See docs/DATA_MODEL.md for the full table schemas these map to.
"""

from garminlens.models.activity import ActivityModel
from garminlens.models.ingest import IngestResultModel, IngestStatus
from garminlens.models.length import LengthModel, ProvenanceModel
from garminlens.models.metric import MetricValueModel
from garminlens.models.set_model import SetModel

__all__ = [
    "ActivityModel",
    "IngestResultModel",
    "IngestStatus",
    "LengthModel",
    "MetricValueModel",
    "ProvenanceModel",
    "SetModel",
]
