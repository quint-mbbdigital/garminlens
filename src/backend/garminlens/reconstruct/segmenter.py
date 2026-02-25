"""
Set segmenter for GarminLens reconstruction.

Converts a flat sequence of length rows into raw segments (candidate sets)
by detecting natural boundaries: rest gaps, stroke type changes, and pace shifts.

All thresholds come from config/heuristics/set_reconstruction.yaml.
No domain values are hard-coded here.

Algorithm (in order of priority):
  1. Idle (is_active=False) lengths accumulate as rest time.
  2. If accumulated rest > max_rest_gap_seconds → boundary between sets.
  3. If stroke_type changes between consecutive active lengths
     AND stroke_change_counts_as_new_set → boundary.
  4. Groups with fewer than minimum_lengths_per_set active lengths
     are merged into an adjacent segment or discarded.

See docs/RECONSTRUCTION.md §set-interval-reconstruction-heuristics.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import polars as pl
from loguru import logger

from garminlens.config.models import SetReconstructionRulesConfig


@dataclass
class RawSegment:
    """
    A candidate set: a contiguous group of active lengths with associated metadata.

    'rest_before_seconds' is the total idle time between the PREVIOUS segment's
    last active length and this segment's first active length.
    'rest_after_seconds' is the gap to the NEXT segment (filled in by the caller).
    """

    active_rows: list[dict]                     # Raw length row dicts (is_active=True)
    rest_before_seconds: float = 0.0            # Inter-set rest from previous segment
    rest_after_seconds: float = 0.0             # Filled in after all segments known
    dominant_stroke_type: str | None = None     # Most common stroke in this segment


class Segmenter:
    """
    Splits a sequence of length rows into RawSegment groups.

    Reads thresholds from config/heuristics/set_reconstruction.yaml.
    The reconstruction engine calls this first; labeling happens separately.

    Usage:
        segmenter = Segmenter(config.set_reconstruction.set_reconstruction)
        segments = segmenter.segment_lengths(lengths_df)
    """

    def __init__(self, rules: SetReconstructionRulesConfig) -> None:
        """
        Args:
            rules: SetReconstructionRulesConfig from config/heuristics/set_reconstruction.yaml.
        """
        self._rules = rules

    def segment_lengths(self, lengths_df: pl.DataFrame) -> list[RawSegment]:
        """
        Segment a DataFrame of length rows into candidate sets.

        Args:
            lengths_df: All length rows for one activity, ordered by length_number.
                        Must contain: is_active, stroke_type, time_seconds, length_number.

        Returns:
            List of RawSegment objects. May be empty if no valid segments found.
        """
        segments: list[RawSegment] = []
        current_active_rows: list[dict] = []
        accumulated_rest: float = 0.0

        for row in lengths_df.iter_rows(named=True):
            if row.get("is_active", True):
                # ── Active length ──────────────────────────────────────────
                if current_active_rows:
                    # Check if this active length continues or breaks the segment
                    boundary_reason = self._check_boundary(
                        previous_rows=current_active_rows,
                        next_row=row,
                        accumulated_rest=accumulated_rest,
                    )
                    if boundary_reason:
                        # Finalise current segment if it meets minimum length requirement
                        if len(current_active_rows) >= self._rules.minimum_lengths_per_set:
                            segment = self._build_segment(current_active_rows, accumulated_rest)
                            segments.append(segment)
                            logger.debug(
                                f"Segment boundary ({boundary_reason}): "
                                f"saved segment with {len(current_active_rows)} lengths, "
                                f"rest_before={accumulated_rest:.1f}s"
                            )
                        else:
                            logger.debug(
                                f"Discarded short group: {len(current_active_rows)} lengths "
                                f"< minimum {self._rules.minimum_lengths_per_set}"
                            )
                        current_active_rows = []
                        accumulated_rest = 0.0

                current_active_rows.append(row)
                accumulated_rest = 0.0  # Reset on every active length added

            else:
                # ── Rest/idle length ───────────────────────────────────────
                rest_time = row.get("time_seconds") or 0.0
                accumulated_rest += float(rest_time)

        # Finalise the last segment
        if current_active_rows and len(current_active_rows) >= self._rules.minimum_lengths_per_set:
            segment = self._build_segment(current_active_rows, accumulated_rest)
            segments.append(segment)

        # Fill in rest_after_seconds for each segment
        for index, segment in enumerate(segments):
            if index + 1 < len(segments):
                segment.rest_after_seconds = segments[index + 1].rest_before_seconds

        logger.info(
            f"Segmentation complete: {len(lengths_df)} lengths → {len(segments)} segments"
        )
        return segments

    # ── Private helpers ───────────────────────────────────────────────────────

    def _check_boundary(
        self,
        previous_rows: list[dict],
        next_row: dict,
        accumulated_rest: float,
    ) -> str | None:
        """
        Check whether a boundary should be drawn before next_row.

        Returns a string describing the reason (for logging), or None if no boundary.
        """
        # Rest gap check (highest priority)
        if accumulated_rest > self._rules.max_rest_gap_seconds:
            return f"rest_gap={accumulated_rest:.1f}s > {self._rules.max_rest_gap_seconds}s"

        # Stroke type change check
        if self._rules.stroke_change_counts_as_new_set:
            prev_stroke = previous_rows[-1].get("stroke_type")
            next_stroke = next_row.get("stroke_type")
            if (
                prev_stroke is not None
                and next_stroke is not None
                and prev_stroke != next_stroke
            ):
                return f"stroke_change: {prev_stroke!r} → {next_stroke!r}"

        return None

    def _build_segment(
        self,
        active_rows: list[dict],
        rest_before_seconds: float,
    ) -> RawSegment:
        """Build a RawSegment from a list of active rows."""
        # Determine dominant stroke type
        stroke_counts: dict[str, int] = {}
        for row in active_rows:
            st = row.get("stroke_type")
            if st:
                stroke_counts[st] = stroke_counts.get(st, 0) + 1
        dominant_stroke = max(stroke_counts, key=lambda s: stroke_counts[s]) if stroke_counts else None

        return RawSegment(
            active_rows=list(active_rows),
            rest_before_seconds=rest_before_seconds,
            dominant_stroke_type=dominant_stroke,
        )
