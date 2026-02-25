"""
Ingestion package for GarminLens.

Public API:
    IngestPipeline — main entry point for ingesting .fit and .zip files
    FolderWatcher  — watchdog-based auto-ingest on filesystem events

Full pipeline: file → FITParser → Deduplicator → QualityChecker →
               Normalizer → IngestStorage → PostIngestHooks → IngestResultModel

See docs/INGESTION.md for the full pipeline description.
See docs/DATA_FLOW.md for end-to-end sequence.
"""

from garminlens.ingest.pipeline import IngestPipeline
from garminlens.ingest.watcher import FolderWatcher

__all__ = ["IngestPipeline", "FolderWatcher"]
