"""
Set labeler for GarminLens reconstruction.

Assigns a human-readable label (warmup, main, drill, sprint, cooldown)
to each RawSegment based on rules from config/heuristics/set_reconstruction.yaml.

Rules are evaluated in config-defined order; first match wins.
All thresholds (pace values, rest ratios, pace factors) come from config only.

See docs/RECONSTRUCTION.md §labeling-logic.
See config/heuristics/set_reconstruction.yaml#labeling_rules.
"""

from __future__ import annotations

from loguru import logger

from garminlens.config.models import LabelingRuleConfig, SetReconstructionRulesConfig
from garminlens.reconstruct.segmenter import RawSegment


class Labeler:
    """
    Assigns set labels to RawSegments using config-driven rules.

    Reads all label rules from SetReconstructionRulesConfig in order.
    Falls back to the "main" rule label if no other rule matches.

    Usage:
        labeler = Labeler(config.set_reconstruction.set_reconstruction)
        label = labeler.label_segment(segment, all_segments, session_median_pace)
    """

    def __init__(self, rules: SetReconstructionRulesConfig) -> None:
        """
        Args:
            rules: SetReconstructionRulesConfig from config/heuristics/set_reconstruction.yaml.
        """
        self._rules = rules
        # Rule order matters — config defines priority; we iterate in YAML order.
        # Pydantic dict preserves insertion order (Python 3.7+).
        self._label_rules: list[tuple[str, LabelingRuleConfig]] = list(
            rules.labeling_rules.items()
        )

    def label_segment(
        self,
        segment: RawSegment,
        all_segments: list[RawSegment],
        session_median_pace: float | None,
    ) -> str:
        """
        Assign a label to a single segment.

        Args:
            segment: The segment to label.
            all_segments: All segments in the session (needed for position checks).
            session_median_pace: Median pace (s/100m) across all active lengths in
                                 the session. Used for sprint detection.

        Returns:
            Label string from config (e.g. "warmup", "main", "sprint", "cooldown").
        """
        is_last = segment is all_segments[-1] if all_segments else False
        is_first = segment is all_segments[0] if all_segments else False
        segment_avg_pace = _compute_avg_pace(segment.active_rows)
        segment_rest_ratio = _compute_rest_ratio(segment)

        for rule_name, rule in self._label_rules:
            if self._matches_rule(
                rule=rule,
                segment=segment,
                is_last=is_last,
                is_first=is_first,
                avg_pace=segment_avg_pace,
                rest_ratio=segment_rest_ratio,
                session_median_pace=session_median_pace,
            ):
                logger.debug(
                    f"Segment ({len(segment.active_rows)} lengths, "
                    f"pace={segment_avg_pace:.1f}s/100m) → label={rule.label!r} "
                    f"(rule={rule_name!r})"
                )
                return rule.label

        # Should not reach here if config has a catch-all "main" rule
        return "main"

    def label_all_segments(
        self,
        all_segments: list[RawSegment],
    ) -> list[str]:
        """
        Label all segments in a session.

        Computes session_median_pace once across all segments for sprint detection.

        Args:
            all_segments: All segments from Segmenter.

        Returns:
            List of label strings, one per segment (same order as input).
        """
        session_median_pace = _compute_session_median_pace(all_segments)
        return [
            self.label_segment(seg, all_segments, session_median_pace)
            for seg in all_segments
        ]

    # ── Rule matching ─────────────────────────────────────────────────────────

    def _matches_rule(
        self,
        rule: LabelingRuleConfig,
        segment: RawSegment,
        is_last: bool,
        is_first: bool,
        avg_pace: float | None,
        rest_ratio: float,
        session_median_pace: float | None,
    ) -> bool:
        """Return True if all conditions in the rule are satisfied by this segment."""
        # must_be_first_set: only applies to the opening segment
        if rule.must_be_first_set and not is_first:
            return False

        # must_be_last_set: only applies to the final segment
        if rule.must_be_last_set and not is_last:
            return False

        # max_pace_seconds_per_100m: segment must be slow enough
        if rule.max_pace_seconds_per_100m is not None and avg_pace is not None:
            if avg_pace < rule.max_pace_seconds_per_100m:
                return False  # Faster than "slow enough" threshold

        # min_rest_ratio: segment must have enough rest (warmup / easy recovery)
        if rule.min_rest_ratio is not None:
            if rest_ratio < rule.min_rest_ratio:
                return False

        # pace_factor_below_median: segment must be significantly faster than median (sprint)
        if rule.pace_factor_below_median is not None and session_median_pace is not None:
            sprint_threshold = session_median_pace * rule.pace_factor_below_median
            if avg_pace is None or avg_pace >= sprint_threshold:
                return False  # Not fast enough to be a sprint

        # max_length_count: sprints must be short
        if rule.max_length_count is not None:
            if len(segment.active_rows) > rule.max_length_count:
                return False

        # explicit_drill_flag: device must have flagged this as a drill
        if rule.explicit_drill_flag:
            has_drill = any(
                str(row.get("stroke_type", "")).lower() == "drill"
                for row in segment.active_rows
            )
            if not has_drill:
                return False

        return True


# ── Module-level helpers ──────────────────────────────────────────────────────


def _compute_avg_pace(active_rows: list[dict]) -> float | None:
    """Compute average pace (s/100m) across active rows."""
    paces: list[float] = []
    for row in active_rows:
        time_s = row.get("time_seconds")
        dist_m = row.get("distance_m")
        if time_s and dist_m and dist_m > 0:
            paces.append((float(time_s) / float(dist_m)) * 100.0)
    return sum(paces) / len(paces) if paces else None


def _compute_rest_ratio(segment: RawSegment) -> float:
    """
    Compute rest_ratio = rest_before / (rest_before + active_swim_time).

    High rest_ratio → the segment has a lot of rest relative to swim time.
    """
    active_time = sum(
        float(row.get("time_seconds") or 0) for row in segment.active_rows
    )
    total = active_time + segment.rest_before_seconds
    return segment.rest_before_seconds / total if total > 0 else 0.0


def _compute_session_median_pace(segments: list[RawSegment]) -> float | None:
    """Compute median pace across all active lengths in the session."""
    all_paces: list[float] = []
    for segment in segments:
        for row in segment.active_rows:
            time_s = row.get("time_seconds")
            dist_m = row.get("distance_m")
            if time_s and dist_m and dist_m > 0:
                all_paces.append((float(time_s) / float(dist_m)) * 100.0)

    if not all_paces:
        return None

    sorted_paces = sorted(all_paces)
    mid = len(sorted_paces) // 2
    if len(sorted_paces) % 2 == 0:
        return (sorted_paces[mid - 1] + sorted_paces[mid]) / 2.0
    return sorted_paces[mid]
