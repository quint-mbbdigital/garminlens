"""
Reconstruction engine for GarminLens.

Orchestrates the full set-reconstruction pipeline for a single activity:
  1. Load raw lengths from DB → pl.DataFrame
  2. Segmenter → list[RawSegment]
  3. Labeler  → list[str] labels
  4. RepeatBlockDetector → list[RepeatBlock]
  5. FlowMetricsComputer → FlowMetrics
  6. Build SetModel list
  7. Persist to sets_{activity_type} table in DuckDB

All heuristic parameters come from config/heuristics/set_reconstruction.yaml.

See docs/RECONSTRUCTION.md, docs/DATA_FLOW.md §step-5.
See docs/DATA_MODEL.md §4 (sets_swim table).
"""

from __future__ import annotations

import json
from typing import Any

import duckdb
import polars as pl
from loguru import logger

from garminlens.config.models import ConfigModel
from garminlens.exceptions import ReconstructionError, StorageError
from garminlens.models.set_model import SetModel
from garminlens.reconstruct.flow_metrics import FlowMetricsComputer
from garminlens.reconstruct.labeler import Labeler
from garminlens.reconstruct.repeat_detector import RepeatBlockDetector
from garminlens.reconstruct.segmenter import RawSegment, Segmenter


class ReconstructionEngine:
    """
    Turns raw per-length records into meaningful sets, labels, and flow metrics.

    Instantiate once at application startup.

    Usage:
        engine = ReconstructionEngine(connection, config)
        sets = engine.reconstruct_for_activity("swim_20260220T143000_abc123")
    """

    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
        config: ConfigModel,
    ) -> None:
        """
        Args:
            connection: Open DuckDB connection.
            config: Loaded ConfigModel — rules from config/heuristics/set_reconstruction.yaml.
        """
        self._conn = connection
        self._config = config
        self._rules = config.set_reconstruction.set_reconstruction
        self._segmenter = Segmenter(self._rules)
        self._labeler = Labeler(self._rules)
        self._repeat_detector = RepeatBlockDetector(self._rules.repeat_detection)
        self._flow_computer = FlowMetricsComputer()

    def reconstruct_for_activity(self, activity_id: str) -> list[SetModel]:
        """
        Run the full reconstruction pipeline for one activity.

        Args:
            activity_id: The activity to reconstruct sets for.

        Returns:
            List of SetModel instances that were persisted to the DB.
            Returns [] if no valid segments found.

        Raises:
            ReconstructionError: If lengths cannot be loaded or persistence fails.
        """
        logger.info(f"Reconstructing sets for activity_id={activity_id}")

        # 1. Load lengths
        df, activity_type = self._load_lengths(activity_id)
        if df.is_empty():
            logger.warning(f"No lengths for activity_id={activity_id} — skipping reconstruction")
            return []

        # 2. Segment
        segments = self._segmenter.segment_lengths(df)
        if not segments:
            logger.warning(f"No segments produced for activity_id={activity_id}")
            return []

        # 3. Label
        labels = self._labeler.label_all_segments(segments)

        # 4. Detect repeats (informational — not yet stored separately in Phase 4)
        repeat_blocks = self._repeat_detector.detect_repeats(segments)
        if repeat_blocks:
            logger.info(
                f"Detected {len(repeat_blocks)} repeat block(s) for "
                f"activity_id={activity_id}: "
                + ", ".join(f"{b.rep_count}×{b.rep_distance_m:.0f}m" for b in repeat_blocks)
            )

        # 5. Flow metrics
        active_distance = float(
            df.filter(pl.col("is_active")).select(
                pl.col("distance_m").sum()
            ).item() or 0.0
        )
        flow = self._flow_computer.compute(segments, active_distance)
        logger.debug(
            f"Flow metrics for activity_id={activity_id}: "
            f"rest_creep={flow.rest_creep_seconds:.1f}s, "
            f"stoppage_rate={flow.stoppage_rate_per_km:.1f}/km, "
            f"max_block={flow.max_continuous_block_lengths} lengths"
        )

        # 6. Build SetModel list
        set_models = self._build_set_models(
            activity_id=activity_id,
            segments=segments,
            labels=labels,
        )

        # 7. Persist
        self._write_sets(set_models, activity_type)

        logger.info(
            f"Reconstruction complete for activity_id={activity_id}: "
            f"{len(set_models)} sets"
        )
        return set_models

    # ── Data loading ──────────────────────────────────────────────────────────

    def _load_lengths(
        self, activity_id: str
    ) -> tuple[pl.DataFrame, str]:
        """
        Load all lengths for the activity from DuckDB.

        Returns:
            Tuple of (lengths_DataFrame, activity_type_string).
        """
        try:
            row = self._conn.execute(
                "SELECT activity_type FROM activities WHERE activity_id = ?",
                [activity_id],
            ).fetchone()
            if row is None:
                raise ReconstructionError(
                    f"Activity not found: activity_id={activity_id}"
                )
            activity_type = str(row[0])

            activity_config = self._config.activities.activities.get(activity_type)
            if not activity_config or not activity_config.supports_lengths:
                return pl.DataFrame(), activity_type

            length_table = activity_config.length_table
            result = self._conn.execute(
                f"SELECT * FROM {length_table} WHERE activity_id = ? ORDER BY length_number",
                [activity_id],
            )
            columns = [desc[0] for desc in result.description]
            rows = result.fetchall()
            if not rows:
                return pl.DataFrame(), activity_type
            col_data: dict[str, list] = {col: [] for col in columns}
            for row in rows:
                for col, val in zip(columns, row):
                    col_data[col].append(val)
            return pl.DataFrame(col_data), activity_type

        except ReconstructionError:
            raise
        except Exception as load_error:
            raise ReconstructionError(
                f"Failed to load lengths for activity_id={activity_id}: {load_error}"
            ) from load_error

    # ── SetModel building ─────────────────────────────────────────────────────

    def _build_set_models(
        self,
        activity_id: str,
        segments: list[RawSegment],
        labels: list[str],
    ) -> list[SetModel]:
        """Build SetModel instances from segments and their labels."""
        set_models: list[SetModel] = []

        for set_number, (segment, label) in enumerate(zip(segments, labels), start=1):
            active_rows = segment.active_rows
            total_distance = sum(float(r.get("distance_m") or 0) for r in active_rows)
            total_time = sum(float(r.get("time_seconds") or 0) for r in active_rows)

            avg_pace = _compute_avg_pace(active_rows)
            avg_swolf = _compute_avg_swolf(active_rows)
            stroke_mix = _compute_stroke_mix(active_rows, total_distance)

            set_models.append(
                SetModel(
                    set_id=f"{activity_id}_{set_number}",
                    activity_id=activity_id,
                    set_number=set_number,
                    label=label,
                    length_count=len(active_rows),
                    total_distance_m=total_distance,
                    total_time_seconds=total_time,
                    rest_seconds=segment.rest_after_seconds,
                    avg_pace=avg_pace,
                    avg_swolf=avg_swolf,
                    stroke_mix=stroke_mix,
                )
            )

        return set_models

    # ── DB persistence ────────────────────────────────────────────────────────

    def _write_sets(
        self,
        set_models: list[SetModel],
        activity_type: str,
    ) -> None:
        """Write SetModel list to the appropriate sets_{activity_type} table."""
        if not set_models:
            return

        activity_config = self._config.activities.activities.get(activity_type)
        if activity_config is None:
            raise StorageError(
                f"No activity config found for type '{activity_type}'"
            )
        set_table = activity_config.set_table

        rows = [
            [
                s.set_id,
                s.activity_id,
                s.set_number,
                s.label,
                s.length_count,
                s.total_distance_m,
                s.total_time_seconds,
                s.rest_seconds,
                s.avg_pace,
                s.avg_swolf,
                json.dumps(s.stroke_mix),
            ]
            for s in set_models
        ]

        try:
            self._conn.executemany(
                f"""
                INSERT INTO {set_table}
                    (set_id, activity_id, set_number, label, length_count,
                     total_distance_m, total_time_seconds, rest_seconds,
                     avg_pace, avg_swolf, stroke_mix)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (set_id) DO UPDATE SET
                    label             = EXCLUDED.label,
                    length_count      = EXCLUDED.length_count,
                    total_distance_m  = EXCLUDED.total_distance_m,
                    total_time_seconds= EXCLUDED.total_time_seconds,
                    rest_seconds      = EXCLUDED.rest_seconds,
                    avg_pace          = EXCLUDED.avg_pace,
                    avg_swolf         = EXCLUDED.avg_swolf,
                    stroke_mix        = EXCLUDED.stroke_mix
                """,
                rows,
            )
            logger.debug(f"Wrote {len(rows)} rows to {set_table}")
        except Exception as db_error:
            raise StorageError(
                f"Failed to write sets to {set_table}: {db_error}"
            ) from db_error


# ── Module-level helpers ──────────────────────────────────────────────────────


def _compute_avg_pace(active_rows: list[dict[str, Any]]) -> float | None:
    """Average pace (s/100m) across active rows."""
    paces = [
        (float(r["time_seconds"]) / float(r["distance_m"])) * 100.0
        for r in active_rows
        if r.get("time_seconds") and r.get("distance_m") and float(r["distance_m"]) > 0
    ]
    return round(sum(paces) / len(paces), 2) if paces else None


def _compute_avg_swolf(active_rows: list[dict[str, Any]]) -> float | None:
    """Median SWOLF across active rows (time + strokes)."""
    swolfs = [
        float(r["time_seconds"]) + float(r["stroke_count"])
        for r in active_rows
        if r.get("time_seconds") is not None and r.get("stroke_count") is not None
    ]
    if not swolfs:
        return None
    sorted_s = sorted(swolfs)
    mid = len(sorted_s) // 2
    if len(sorted_s) % 2 == 0:
        return round((sorted_s[mid - 1] + sorted_s[mid]) / 2.0, 2)
    return round(sorted_s[mid], 2)


def _compute_stroke_mix(
    active_rows: list[dict[str, Any]],
    total_distance: float,
) -> dict[str, float]:
    """Percentage of distance by stroke type."""
    if total_distance == 0:
        return {}

    stroke_distances: dict[str, float] = {}
    for row in active_rows:
        stroke = str(row.get("stroke_type") or "unknown")
        dist = float(row.get("distance_m") or 0)
        stroke_distances[stroke] = stroke_distances.get(stroke, 0.0) + dist

    return {
        stroke: round(dist / total_distance * 100.0, 1)
        for stroke, dist in sorted(stroke_distances.items())
    }
