"""
Data quality checker for GarminLens ingestion pipeline.

Runs after parsing, before storage. Two tiers:
  Hard checks  — raise QualityGateError; activity is quarantined.
  Soft checks  — return flag strings; activity is stored with quality_flags set.

All thresholds come from config/heuristics/quality_checks.yaml (via QualityChecksConfig).
No numeric thresholds are hard-coded in this file.

See docs/QUALITY_AND_NORMALIZATION.md for the full check catalogue.
See docs/INGESTION.md §error-handling-and-resilience.
"""

from __future__ import annotations

from typing import Any

from loguru import logger

from garminlens.config.models import QualityChecksConfig
from garminlens.exceptions import QualityGateError

# Type alias for raw length dict (as returned by FITParser before model validation)
RawLengthDict = dict[str, Any]


class QualityChecker:
    """
    Validates activity data against quality thresholds from config/heuristics/quality_checks.yaml.

    Instantiate once with the loaded QualityChecksConfig and reuse across activities.

    Usage:
        checker = QualityChecker(config.quality_checks)
        checker.run_hard_checks(raw_lengths)            # raises QualityGateError on failure
        flags = checker.run_soft_checks(raw_lengths)    # returns list[str]
    """

    def __init__(self, quality_config: QualityChecksConfig) -> None:
        """
        Args:
            quality_config: Validated QualityChecksConfig from config/heuristics/quality_checks.yaml.
        """
        self._hard = quality_config.hard_failures
        self._soft = quality_config.soft_flags

    # ── Hard quality checks (quarantine on failure) ───────────────────────────

    def run_hard_checks(
        self,
        raw_lengths: list[RawLengthDict],
        activity_id: str | None = None,
    ) -> None:
        """
        Run hard quality checks on a list of raw length dicts.

        Raises QualityGateError immediately on the first impossible value found.
        The caller (IngestPipeline) should catch this and move the file to quarantine.

        Args:
            raw_lengths: List of raw length dicts from FITParser.
                         Expected keys: time_seconds, distance_m, stroke_count, is_active.
            activity_id: Optional activity ID for error context.

        Raises:
            QualityGateError: If any hard check fails.
        """
        for index, length in enumerate(raw_lengths):
            length_number = index + 1
            is_active = length.get("is_active", True)

            # Skip rest lengths for distance/pace checks
            if not is_active:
                continue

            distance_m = length.get("distance_m")
            time_seconds = length.get("time_seconds")
            stroke_count = length.get("stroke_count")

            # Absolute minimum length duration — pool-size-independent.
            # Checked pre-normalization (before distance_m is set from pool_length).
            # 5.0s is physically impossible for any standard pool length under any stroke.
            if (
                time_seconds is not None
                and time_seconds < self._hard.min_active_length_time_seconds
            ):
                raise QualityGateError(
                    reason=(
                        f"Length #{length_number} has impossibly short duration "
                        f"{time_seconds:.3f}s "
                        f"(minimum is {self._hard.min_active_length_time_seconds}s — "
                        f"no human swims any standard pool length that fast)"
                    ),
                    activity_id=activity_id,
                )

            # Negative or zero distance
            if distance_m is not None and distance_m < self._hard.min_distance_m:
                raise QualityGateError(
                    reason=(
                        f"Length #{length_number} has impossible distance_m={distance_m:.2f} "
                        f"(minimum is {self._hard.min_distance_m}m)"
                    ),
                    activity_id=activity_id,
                )

            # Impossible pace (requires both time and distance)
            if (
                distance_m is not None
                and distance_m > 0
                and time_seconds is not None
                and time_seconds > 0
            ):
                pace_per_100m = (time_seconds / distance_m) * 100.0
                if pace_per_100m < self._hard.min_pace_seconds_per_100m:
                    raise QualityGateError(
                        reason=(
                            f"Length #{length_number} has physically impossible pace "
                            f"{pace_per_100m:.1f}s/100m "
                            f"(minimum is {self._hard.min_pace_seconds_per_100m}s/100m — "
                            f"no human swims that fast)"
                        ),
                        activity_id=activity_id,
                    )
                if pace_per_100m > self._hard.max_pace_seconds_per_100m:
                    raise QualityGateError(
                        reason=(
                            f"Length #{length_number} has impossible pace "
                            f"{pace_per_100m:.1f}s/100m "
                            f"(maximum is {self._hard.max_pace_seconds_per_100m}s/100m)"
                        ),
                        activity_id=activity_id,
                    )

            # Impossible stroke count
            if stroke_count is not None:
                if stroke_count > self._hard.max_stroke_count_per_length:
                    raise QualityGateError(
                        reason=(
                            f"Length #{length_number} has impossible stroke_count={stroke_count} "
                            f"(maximum is {self._hard.max_stroke_count_per_length})"
                        ),
                        activity_id=activity_id,
                    )
                if stroke_count < self._hard.min_stroke_count_per_length:
                    raise QualityGateError(
                        reason=(
                            f"Length #{length_number} has stroke_count={stroke_count} "
                            f"(minimum is {self._hard.min_stroke_count_per_length} for active lengths)"
                        ),
                        activity_id=activity_id,
                    )

        logger.debug(
            f"Hard quality checks passed for {len(raw_lengths)} lengths "
            f"(activity_id={activity_id})"
        )

    # ── Soft quality checks (flag, do not quarantine) ─────────────────────────

    def run_soft_checks(
        self,
        raw_lengths: list[RawLengthDict],
        activity_id: str | None = None,
    ) -> list[str]:
        """
        Run soft quality checks and return a list of flag key strings.

        Flags are stored in activities.metadata.quality_flags and shown in
        the data health dashboard. They do NOT prevent ingestion.

        Flag key strings correspond to keys in config/ui/labels.yaml#quality_flags.

        Args:
            raw_lengths: List of raw length dicts from FITParser.
            activity_id: Optional activity ID for log context.

        Returns:
            List of quality flag key strings (may be empty if all checks pass).
        """
        flags: list[str] = []

        if not raw_lengths:
            logger.warning(f"No lengths to quality-check (activity_id={activity_id})")
            return flags

        active_lengths = [ln for ln in raw_lengths if ln.get("is_active", True)]

        flags.extend(self._check_short_active_lengths(active_lengths))
        flags.extend(self._check_pace_outliers(active_lengths))
        flags.extend(self._check_stroke_count_outliers(active_lengths))
        flags.extend(self._check_mixed_stroke_types(active_lengths))
        flags.extend(self._check_hr_values(raw_lengths))

        if flags:
            logger.info(
                f"Soft quality flags for activity_id={activity_id}: {flags}"
            )
        else:
            logger.debug(f"All soft quality checks passed (activity_id={activity_id})")

        return flags

    def check_pool_confidence(self, confidence: float) -> list[str]:
        """
        Check if pool-length detection confidence meets the threshold.

        Called separately because confidence is computed by the normalizer,
        not available in the raw length dicts.

        Args:
            confidence: Pool confidence score from 0.0 to 1.0.

        Returns:
            ["low_pool_confidence"] if confidence is below threshold, else [].
        """
        if confidence < self._soft.pool_confidence_below:
            logger.warning(
                f"Pool confidence {confidence:.2f} below threshold "
                f"{self._soft.pool_confidence_below:.2f} — flagging"
            )
            return ["low_pool_confidence"]
        return []

    def check_hr_samples(self, hr_bpm_values: list[int]) -> list[str]:
        """
        Check heart-rate samples for impossible values and spikes.

        Args:
            hr_bpm_values: List of HR readings from hr_samples (ordered by timestamp).

        Returns:
            List of flag keys: may include "hr_spike".
        """
        flags: list[str] = []
        if not hr_bpm_values:
            return flags

        previous_hr: int | None = None
        for hr_value in hr_bpm_values:
            if previous_hr is not None:
                delta = abs(hr_value - previous_hr)
                if delta > self._soft.hr_spike_bpm_threshold:
                    flags.append("hr_spike")
                    logger.debug(
                        f"HR spike detected: {previous_hr} → {hr_value} bpm "
                        f"(delta={delta}, threshold={self._soft.hr_spike_bpm_threshold})"
                    )
                    break  # One flag is enough; avoid flooding
            previous_hr = hr_value

        return flags

    # ── Private soft-check helpers ────────────────────────────────────────────

    def _check_short_active_lengths(
        self, active_lengths: list[RawLengthDict]
    ) -> list[str]:
        """Flag if any active length is suspiciously short (push-off artifact)."""
        for length in active_lengths:
            time_seconds = length.get("time_seconds")
            if (
                time_seconds is not None
                and time_seconds < self._soft.min_active_length_seconds
            ):
                return ["short_active_length"]
        return []

    def _check_pace_outliers(self, active_lengths: list[RawLengthDict]) -> list[str]:
        """Flag if any active length has a pace that is an outlier (IQR method)."""
        pace_values = [
            (ln["time_seconds"] / ln["distance_m"]) * 100.0
            for ln in active_lengths
            if (
                ln.get("time_seconds") is not None
                and ln.get("distance_m") is not None
                and ln["distance_m"] > 0
                and ln["time_seconds"] > 0
            )
        ]
        if len(pace_values) < 4:
            return []

        sorted_paces = sorted(pace_values)
        q1, q3 = _quartiles(sorted_paces)
        iqr = q3 - q1
        upper_bound = q3 + self._soft.outlier_iqr_multiplier * iqr
        lower_bound = q1 - self._soft.outlier_iqr_multiplier * iqr

        has_outlier = any(p > upper_bound or p < lower_bound for p in pace_values)
        return ["outlier_pace"] if has_outlier else []

    def _check_stroke_count_outliers(
        self, active_lengths: list[RawLengthDict]
    ) -> list[str]:
        """Flag if any stroke count is an outlier (IQR method)."""
        stroke_values = [
            float(ln["stroke_count"])
            for ln in active_lengths
            if ln.get("stroke_count") is not None
        ]
        if len(stroke_values) < 4:
            return []

        sorted_strokes = sorted(stroke_values)
        q1, q3 = _quartiles(sorted_strokes)
        iqr = q3 - q1
        upper_bound = q3 + self._soft.outlier_iqr_multiplier * iqr
        lower_bound = max(0.0, q1 - self._soft.outlier_iqr_multiplier * iqr)

        has_outlier = any(
            s > upper_bound or s < lower_bound for s in stroke_values
        )
        return ["outlier_swolf"] if has_outlier else []

    def _check_mixed_stroke_types(
        self, active_lengths: list[RawLengthDict]
    ) -> list[str]:
        """
        Flag if more than soft_flags.mixed_stroke_pct_threshold fraction of active
        lengths have a stroke type that differs from the session majority.
        Drill lengths (stroke_type == "drill") are excluded from the majority count.
        """
        stroke_types = [
            ln.get("stroke_type")
            for ln in active_lengths
            if ln.get("stroke_type") is not None and ln.get("stroke_type") != "drill"
        ]
        if len(stroke_types) < 4:
            return []

        # Find the majority stroke type
        type_counts: dict[str, int] = {}
        for stroke_type in stroke_types:
            type_counts[stroke_type] = type_counts.get(stroke_type, 0) + 1
        majority_type = max(type_counts, key=lambda t: type_counts[t])

        minority_count = sum(1 for s in stroke_types if s != majority_type)
        minority_fraction = minority_count / len(stroke_types)

        if minority_fraction > self._soft.mixed_stroke_pct_threshold:
            return ["mixed_strokes"]
        return []

    def _check_hr_values(self, all_lengths: list[RawLengthDict]) -> list[str]:
        """Flag if any HR value is outside the physiological range."""
        for length in all_lengths:
            hr = length.get("hr_avg_bpm")
            if hr is not None:
                if hr > self._soft.max_hr_bpm or hr < self._soft.min_hr_bpm:
                    return ["hr_spike"]
        return []


# ── Module-level helper ────────────────────────────────────────────────────────


def _quartiles(sorted_values: list[float]) -> tuple[float, float]:
    """
    Compute Q1 and Q3 for a sorted list of floats.

    Uses the inclusive method: Q1 = median of lower half, Q3 = median of upper half.
    Requires at least 4 values (caller's responsibility).
    """
    count = len(sorted_values)
    mid = count // 2

    lower_half = sorted_values[:mid]
    upper_half = sorted_values[mid + (count % 2):]

    q1 = _median(lower_half)
    q3 = _median(upper_half)
    return q1, q3


def _median(values: list[float]) -> float:
    """Return the median of a non-empty sorted list."""
    count = len(values)
    mid = count // 2
    if count % 2 == 0:
        return (values[mid - 1] + values[mid]) / 2.0
    return values[mid]
