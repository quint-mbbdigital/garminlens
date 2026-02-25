"""
Metrics computation package for GarminLens.

Public API:
    MetricEngine — compute and cache metrics for a given activity_id
    MetricRegistry — loads metric definitions from config/metrics/*.yaml

All metric formulas are declared in config/metrics/*.yaml.
Custom UDFs (formula: "custom:*") are registered in metrics/registry.py.

See docs/METRICS.md, docs/CONFIGURATION.md#metrics.
"""

from garminlens.metrics.engine import MetricEngine
from garminlens.metrics.registry import MetricRegistry

__all__ = ["MetricEngine", "MetricRegistry"]
