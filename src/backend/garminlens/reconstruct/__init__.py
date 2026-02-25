"""
Set reconstruction package for GarminLens.

Public API:
    ReconstructionEngine — turn raw lengths into labelled sets, persisted to sets_swim

Full pipeline: lengths → Segmenter → Labeler → RepeatBlockDetector →
               FlowMetricsComputer → sets_swim rows

All heuristic parameters (rest gaps, pace thresholds, label rules) come from
config/heuristics/set_reconstruction.yaml.

See docs/RECONSTRUCTION.md, docs/DATA_FLOW.md §step-5.
"""

from garminlens.reconstruct.engine import ReconstructionEngine

__all__ = ["ReconstructionEngine"]
