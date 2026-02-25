"""
Shared utility functions for GarminLens.

All utilities are generic (no sport-specific logic) and config-driven.
Domain rules live in config/ — utils only perform mechanical operations.

Public API:
    configure_logging(log_level, json_mode)
    compute_file_hash_sha256(file_path) -> str
    UnitConverter(config)
    build_provenance(source_fields, transforms, config_version) -> ProvenanceModel
    QualityChecker(config)
    safe_divide, require_columns, compute_iqr_bounds  (Polars helpers)

See docs/TECHNICAL_STANDARDS.md §3 for code standards.
"""

from garminlens.utils.hashing import compute_file_hash_sha256
from garminlens.utils.logging import configure_logging
from garminlens.utils.polars_helpers import (
    compute_iqr_bounds,
    require_columns,
    safe_divide,
)
from garminlens.utils.provenance import build_provenance, serialize_provenance
from garminlens.utils.quality import QualityChecker
from garminlens.utils.units import UnitConverter

__all__ = [
    "compute_file_hash_sha256",
    "configure_logging",
    "compute_iqr_bounds",
    "require_columns",
    "safe_divide",
    "build_provenance",
    "serialize_provenance",
    "QualityChecker",
    "UnitConverter",
]
