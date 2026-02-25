"""
Repeat block detector for GarminLens reconstruction.

Detects repeat patterns (e.g. "8×25m" or "4×100m") within a list of segments.
A repeat block is a sequence of consecutive segments with similar distance and pace.

All thresholds come from config/heuristics/set_reconstruction.yaml#repeat_detection.

See docs/RECONSTRUCTION.md §repeat-block-detection.
"""

from __future__ import annotations

from dataclasses import dataclass

from loguru import logger

from garminlens.config.models import RepeatDetectionConfig
from garminlens.reconstruct.segmenter import RawSegment


@dataclass
class RepeatBlock:
    """
    A detected repeat block: a sequence of similar consecutive segments.

    Example: 8×25m freestyle = 8 segments of similar distance and pace.
    """

    segment_indices: list[int]       # Indices into the all_segments list
    rep_count: int                   # Number of repetitions
    rep_distance_m: float            # Nominal distance per rep (meters)
    avg_pace: float | None           # Average pace across all reps (s/100m)
    pace_variation_pct: float        # Observed pace variation within block (%)


class RepeatBlockDetector:
    """
    Detects repeat block patterns within a sequence of RawSegments.

    Scans consecutive segments for similar distance and pace, grouping
    them into RepeatBlock structures for display in the workout card.

    Usage:
        detector = RepeatBlockDetector(config.set_reconstruction.set_reconstruction.repeat_detection)
        blocks = detector.detect_repeats(segments)
    """

    def __init__(self, repeat_config: RepeatDetectionConfig) -> None:
        """
        Args:
            repeat_config: RepeatDetectionConfig from set_reconstruction.yaml#repeat_detection.
        """
        self._config = repeat_config

    def detect_repeats(
        self,
        segments: list[RawSegment],
    ) -> list[RepeatBlock]:
        """
        Scan all segments for repeat block patterns.

        Args:
            segments: Ordered list of RawSegments from Segmenter.

        Returns:
            List of RepeatBlock objects. Segments may participate in at most one block.
        """
        if len(segments) < self._config.minimum_reps:
            return []

        blocks: list[RepeatBlock] = []
        used_indices: set[int] = set()

        index = 0
        while index < len(segments):
            if index in used_indices:
                index += 1
                continue

            # Try to extend a repeat block starting at `index`
            block_indices = [index]
            reference_distance = _segment_total_distance(segments[index])
            reference_pace = _segment_avg_pace(segments[index])

            for next_index in range(index + 1, len(segments)):
                if next_index in used_indices:
                    break

                candidate_distance = _segment_total_distance(segments[next_index])
                candidate_pace = _segment_avg_pace(segments[next_index])

                if not self._distances_match(reference_distance, candidate_distance):
                    break
                if not self._paces_match(reference_pace, candidate_pace):
                    break

                block_indices.append(next_index)

            if len(block_indices) >= self._config.minimum_reps:
                block = self._build_block(block_indices, segments)
                blocks.append(block)
                used_indices.update(block_indices)
                logger.debug(
                    f"Repeat block detected: {block.rep_count}×"
                    f"{block.rep_distance_m:.0f}m "
                    f"(indices={block_indices})"
                )
                index = block_indices[-1] + 1
            else:
                index += 1

        return blocks

    # ── Private helpers ───────────────────────────────────────────────────────

    def _distances_match(
        self,
        reference: float | None,
        candidate: float | None,
    ) -> bool:
        """Return True if two distances are within max_distance_variation_pct."""
        if reference is None or candidate is None or reference == 0:
            return False
        variation_pct = abs(candidate - reference) / reference * 100.0
        return variation_pct <= self._config.max_distance_variation_pct

    def _paces_match(
        self,
        reference: float | None,
        candidate: float | None,
    ) -> bool:
        """Return True if two pace values are within max_pace_variation_pct."""
        if reference is None or candidate is None or reference == 0:
            return True  # No pace data — don't disqualify on pace grounds
        variation_pct = abs(candidate - reference) / reference * 100.0
        return variation_pct <= self._config.max_pace_variation_pct

    def _build_block(
        self,
        indices: list[int],
        segments: list[RawSegment],
    ) -> RepeatBlock:
        """Construct a RepeatBlock from the detected index list."""
        block_segments = [segments[i] for i in indices]
        distances = [_segment_total_distance(s) for s in block_segments if _segment_total_distance(s)]
        paces = [_segment_avg_pace(s) for s in block_segments if _segment_avg_pace(s)]

        rep_distance = sum(distances) / len(distances) if distances else 0.0
        avg_pace = sum(paces) / len(paces) if paces else None

        if paces and len(paces) >= 2 and avg_pace:
            pace_variation = (max(paces) - min(paces)) / avg_pace * 100.0
        else:
            pace_variation = 0.0

        return RepeatBlock(
            segment_indices=indices,
            rep_count=len(indices),
            rep_distance_m=round(rep_distance, 1),
            avg_pace=round(avg_pace, 2) if avg_pace else None,
            pace_variation_pct=round(pace_variation, 1),
        )


# ── Module-level helpers ──────────────────────────────────────────────────────


def _segment_total_distance(segment: RawSegment) -> float | None:
    """Total distance of active lengths in the segment."""
    total = sum(float(row.get("distance_m") or 0) for row in segment.active_rows)
    return total if total > 0 else None


def _segment_avg_pace(segment: RawSegment) -> float | None:
    """Average pace (s/100m) across active rows in the segment."""
    paces: list[float] = []
    for row in segment.active_rows:
        time_s = row.get("time_seconds")
        dist_m = row.get("distance_m")
        if time_s and dist_m and float(dist_m) > 0:
            paces.append((float(time_s) / float(dist_m)) * 100.0)
    return sum(paces) / len(paces) if paces else None
