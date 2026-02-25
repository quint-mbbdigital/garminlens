"""
Flow metrics computation for GarminLens reconstruction.

Computes session-level "flow" metrics that characterise how continuously
and efficiently the athlete swam: rest creep, stoppage rate, and
continuous block length. These feed directly into coaching lever selection.

All computations are pure functions — no DB access, no side effects.

See docs/RECONSTRUCTION.md §wall-behavior-and-flow-metrics.
See docs/COACHING.md (flow_stoppage lever).
"""

from __future__ import annotations

from dataclasses import dataclass

from garminlens.reconstruct.segmenter import RawSegment


@dataclass
class FlowMetrics:
    """
    Session-level flow characteristics derived from reconstructed segments.

    rest_creep_seconds: How much average rest grows from first to second half.
    stoppage_rate_per_km: Number of rest periods > threshold per km of active swim.
    max_continuous_block_lengths: Longest run of active lengths without a rest boundary.
    avg_rest_seconds: Mean inter-set rest across all segments with rest.
    """

    rest_creep_seconds: float
    stoppage_rate_per_km: float
    max_continuous_block_lengths: int
    avg_rest_seconds: float


class FlowMetricsComputer:
    """
    Computes FlowMetrics from a list of reconstructed segments.

    No config dependency — all computations are pure arithmetic on segment data.

    Usage:
        fmc = FlowMetricsComputer()
        flow = fmc.compute(segments, active_distance_m)
    """

    def compute(
        self,
        segments: list[RawSegment],
        active_distance_m: float,
    ) -> FlowMetrics:
        """
        Compute all flow metrics for a session.

        Args:
            segments: All reconstructed segments from Segmenter (labelled or unlabelled).
            active_distance_m: Total active swimming distance in meters.

        Returns:
            FlowMetrics dataclass.
        """
        rest_creep = self._compute_rest_creep(segments)
        stoppage_rate = self._compute_stoppage_rate(segments, active_distance_m)
        max_block = self._compute_max_continuous_block(segments)
        avg_rest = self._compute_avg_rest(segments)

        return FlowMetrics(
            rest_creep_seconds=rest_creep,
            stoppage_rate_per_km=stoppage_rate,
            max_continuous_block_lengths=max_block,
            avg_rest_seconds=avg_rest,
        )

    # ── Private helpers ───────────────────────────────────────────────────────

    def _compute_rest_creep(self, segments: list[RawSegment]) -> float:
        """
        Rest creep: average inter-set rest in second half minus first half.

        Uses rest_before_seconds for each segment as the inter-set rest duration.
        Segments with rest_before=0 (first segment or no inter-set rest) are excluded.
        """
        rests = [s.rest_before_seconds for s in segments if s.rest_before_seconds > 0]
        if len(rests) < 4:
            return 0.0

        mid = len(rests) // 2
        first_half_avg = sum(rests[:mid]) / mid
        second_half_avg = sum(rests[mid:]) / len(rests[mid:])
        return round(max(0.0, second_half_avg - first_half_avg), 2)

    def _compute_stoppage_rate(
        self,
        segments: list[RawSegment],
        active_distance_m: float,
    ) -> float:
        """
        Stoppage rate: number of meaningful rest periods per km of active swimming.

        A "stop" is any inter-set rest > 0 seconds.
        """
        if active_distance_m <= 0:
            return 0.0

        stop_count = sum(1 for s in segments if s.rest_before_seconds > 0)
        distance_km = active_distance_m / 1000.0
        return round(stop_count / distance_km, 2) if distance_km > 0 else 0.0

    def _compute_max_continuous_block(self, segments: list[RawSegment]) -> int:
        """
        Max continuous block length: most active lengths in a single segment.

        This is the largest number of lengths swum without an inter-set boundary.
        Higher = more flow.
        """
        if not segments:
            return 0
        return max(len(s.active_rows) for s in segments)

    def _compute_avg_rest(self, segments: list[RawSegment]) -> float:
        """
        Average inter-set rest in seconds across all segments that have rest.
        """
        rests = [s.rest_before_seconds for s in segments if s.rest_before_seconds > 0]
        if not rests:
            return 0.0
        return round(sum(rests) / len(rests), 2)
