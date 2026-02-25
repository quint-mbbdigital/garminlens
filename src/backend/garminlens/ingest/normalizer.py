"""
Data normalizer for GarminLens ingestion.

Converts raw FITParsedData into typed Pydantic models (ActivityModel, LengthModel)
with all values in SI/canonical units (meters, seconds, UTC timestamps).

Responsibilities:
1. Map FIT sport string → config activity_type (via config/activities.yaml)
2. Infer pool length and unit system (via config/pool.yaml)
3. Convert pool lengths from yards to meters where needed
4. Attach UTC timezone to naive FIT timestamps
5. Generate deterministic activity_id from hash
6. Build LengthModel list with correct distance_m per length
7. Collect HR sample dicts for hr_samples table

All unit conversion uses UnitConverter (driven by config/units.yaml).
Pool detection uses KnownPoolLength list from config/pool.yaml.
No sport-specific values are hard-coded here.

See docs/INGESTION.md §normalization.
See docs/QUALITY_AND_NORMALIZATION.md §normalization-rules.
See docs/DATA_MODEL.md §1,2.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from loguru import logger

from garminlens.config.models import ConfigModel
from garminlens.exceptions import ParseError
from garminlens.ingest.parser import FITParsedData
from garminlens.models.activity import ActivityModel
from garminlens.models.length import LengthModel, ProvenanceModel
from garminlens.utils.provenance import build_passthrough_provenance
from garminlens.utils.units import UnitConverter


@dataclass
class NormalizedActivity:
    """Result of normalization — ready for storage."""

    activity: ActivityModel
    lengths: list[LengthModel]
    hr_samples: list[dict[str, Any]]   # Raw dicts for hr_samples table
    pool_length_m: float
    pool_confidence: float
    unit_system: str                   # "meters" or "yards"


class Normalizer:
    """
    Converts FITParsedData into canonical GarminLens data models.

    Instantiate once with the loaded ConfigModel and reuse across activities.

    Usage:
        normalizer = Normalizer(config)
        result = normalizer.normalize(parsed_data, raw_fit_hash)
    """

    def __init__(self, config: ConfigModel) -> None:
        """
        Args:
            config: Fully loaded ConfigModel from garminlens.config.load_config().
        """
        self._config = config
        self._unit_converter = UnitConverter(config.units)
        self._activities_config = config.activities.activities
        self._pool_config = config.pool
        self._defaults_config = config.defaults

    def normalize(
        self,
        parsed: FITParsedData,
        raw_fit_hash: str,
    ) -> NormalizedActivity:
        """
        Normalize raw FIT data into typed models in canonical SI units.

        Args:
            parsed: Raw FITParsedData from FITParser.
            raw_fit_hash: SHA-256 hex digest of the original .fit file.

        Returns:
            NormalizedActivity with all models and pool metadata.

        Raises:
            ParseError: If the activity type cannot be mapped or session data is unusable.
        """
        # 1. Map FIT sport → internal activity_type
        activity_type = self._map_activity_type(parsed.raw_sport, parsed.raw_sub_sport)

        # 2. Extract session timestamps and duration
        start_ts = self._extract_start_time(parsed.session_fields)
        end_ts = self._extract_end_time(parsed.session_fields, start_ts)
        duration_seconds = self._safe_int(
            parsed.session_fields.get("total_elapsed_time")
        )
        total_distance_fit = self._safe_float(parsed.session_fields.get("total_distance"))

        # 3. Pool detection (swimming-specific but handled generically via config)
        pool_length_m, pool_confidence = self._detect_pool_length(parsed.session_fields)
        unit_system = self._unit_converter.infer_unit_system_from_pool_length(pool_length_m)

        # 4. Generate deterministic activity_id
        activity_id = self._generate_activity_id(
            raw_fit_hash=raw_fit_hash,
            activity_type=activity_type,
            start_ts=start_ts,
        )

        # 5. Build ActivityModel
        device_id = self._build_device_id(parsed.device_metadata)
        total_distance_m = (
            total_distance_fit if total_distance_fit is not None else None
        )

        activity = ActivityModel(
            activity_id=activity_id,
            activity_type=activity_type,
            start_ts=start_ts,
            end_ts=end_ts,
            duration_seconds=duration_seconds,
            distance_m=total_distance_m,
            device_id=device_id,
            raw_fit_hash=raw_fit_hash,
            schema_version=1,
            metadata={
                "pool_length_m": pool_length_m,
                "pool_confidence": pool_confidence,
                "unit_system": unit_system,
                "raw_sport": parsed.raw_sport,
                "raw_sub_sport": parsed.raw_sub_sport,
                "device_metadata": parsed.device_metadata,
                "quality_flags": [],   # Populated by QualityChecker after normalization
            },
        )

        # 6. Build LengthModel list
        activity_config = self._activities_config.get(activity_type)
        lengths = self._build_lengths(
            parsed.lengths,
            activity_id=activity_id,
            pool_length_m=pool_length_m,
            activity_config_exists=activity_config is not None
            and getattr(activity_config, "supports_lengths", False),
        )

        # 7. Build HR sample dicts
        hr_samples = self._build_hr_samples(parsed.hr_samples, activity_id)

        logger.debug(
            f"Normalized activity_id={activity_id}: type={activity_type}, "
            f"pool={pool_length_m}m (confidence={pool_confidence:.2f}), "
            f"lengths={len(lengths)}, hr_samples={len(hr_samples)}"
        )

        return NormalizedActivity(
            activity=activity,
            lengths=lengths,
            hr_samples=hr_samples,
            pool_length_m=pool_length_m,
            pool_confidence=pool_confidence,
            unit_system=unit_system,
        )

    # ── Activity type mapping ─────────────────────────────────────────────────

    def _map_activity_type(self, raw_sport: str, raw_sub_sport: str | None) -> str:
        """
        Map a FIT sport string to a GarminLens activity_type using config/activities.yaml.

        Checks fit_sport_type and fit_sub_sport_types for each activity in config.
        Falls back to 'unknown' if no match found (still ingested, just uncategorised).

        Args:
            raw_sport: FIT sport field value (e.g. "swimming").
            raw_sub_sport: FIT sub_sport field value (e.g. "lap_swimming").

        Returns:
            Internal activity_type string (e.g. "swim").
        """
        raw_sport_lower = raw_sport.lower()
        raw_sub_lower = raw_sub_sport.lower() if raw_sub_sport else None

        for activity_type, activity_config in self._activities_config.items():
            fit_sport = (activity_config.fit_sport_type or "").lower()
            fit_sub_sports = [s.lower() for s in activity_config.fit_sub_sport_types]

            if raw_sport_lower == fit_sport:
                # Sub-sport match is a bonus — primary match on sport is sufficient
                logger.debug(
                    f"Mapped FIT sport={raw_sport!r} → activity_type={activity_type!r}"
                )
                return activity_type

            if raw_sub_lower and raw_sub_lower in fit_sub_sports:
                logger.debug(
                    f"Mapped FIT sub_sport={raw_sub_sport!r} → activity_type={activity_type!r}"
                )
                return activity_type

        logger.warning(
            f"No activity_type match for sport={raw_sport!r}, sub_sport={raw_sub_sport!r}. "
            f"Falling back to default_activity from config/defaults.yaml."
        )
        return self._defaults_config.ingest.default_activity_type

    # ── Timestamp handling ────────────────────────────────────────────────────

    def _extract_start_time(self, session_fields: dict[str, Any]) -> datetime:
        """
        Extract and UTC-ify the activity start time from session fields.

        FIT timestamps are UTC but fitparse returns naive datetime objects.
        We attach UTC tzinfo per TECHNICAL_STANDARDS.md §6.
        """
        raw_start = session_fields.get("start_time") or session_fields.get("time_created")
        if raw_start is None:
            raise ParseError(
                "FIT session message has no start_time or time_created field. "
                "Cannot determine activity start time."
            )

        if isinstance(raw_start, datetime):
            if raw_start.tzinfo is None:
                return raw_start.replace(tzinfo=timezone.utc)
            return raw_start

        raise ParseError(
            f"Unexpected start_time type {type(raw_start).__name__!r}. "
            f"Expected datetime, got {raw_start!r}"
        )

    def _extract_end_time(
        self,
        session_fields: dict[str, Any],
        start_ts: datetime,
    ) -> datetime | None:
        """
        Compute end_ts from start_ts + total_elapsed_time, or return None.
        """
        elapsed = self._safe_float(session_fields.get("total_elapsed_time"))
        if elapsed is not None and elapsed > 0:
            from datetime import timedelta

            return start_ts + timedelta(seconds=elapsed)
        return None

    # ── Pool detection ────────────────────────────────────────────────────────

    def _detect_pool_length(
        self,
        session_fields: dict[str, Any],
    ) -> tuple[float, float]:
        """
        Detect pool length in meters and compute a confidence score.

        Algorithm:
        1. Read pool_length from FIT session message.
        2. Determine if it's in meters or centimeters (config/pool.yaml).
        3. Match against known pool lengths with tolerance.
        4. Return (pool_length_m, confidence) where 0.0 ≤ confidence ≤ 1.0.

        Returns:
            Tuple of (pool_length_meters, confidence_score).
            On failure: (default_fallback_pool_length_m, 0.1).
        """
        raw_pool_length = self._safe_float(session_fields.get("pool_length"))

        if raw_pool_length is None or raw_pool_length <= 0:
            logger.debug("No pool_length in FIT session — using config fallback")
            return self._pool_config.default_fallback_pool_length_m, 0.10

        # Normalise from FIT units to meters
        pool_length_m = self._normalise_pool_length_to_meters(raw_pool_length)

        # Match against known pool lengths
        best_match_m, confidence = self._match_known_pool_length(pool_length_m)

        logger.debug(
            f"Pool detection: raw={raw_pool_length}, normalised={pool_length_m:.3f}m, "
            f"matched={best_match_m}m, confidence={confidence:.2f}"
        )
        return best_match_m, confidence

    def _normalise_pool_length_to_meters(self, raw_value: float) -> float:
        """
        Convert raw FIT pool_length to meters based on pool.yaml#fit_pool_length_unit.

        Some older Garmin firmware reports pool_length in centimeters.
        Threshold: if raw_value > 200, assume centimeters and divide by 100.
        """
        fit_unit = self._pool_config.fit_pool_length_unit

        if fit_unit == "centimeters" or raw_value > 200:
            # Heuristic: values > 200 are almost certainly centimeters
            return raw_value / 100.0

        return raw_value

    def _match_known_pool_length(
        self, pool_length_m: float
    ) -> tuple[float, float]:
        """
        Find the closest known pool length and compute confidence.

        Confidence = 1.0 - (delta / tolerance). Clamped to [0.0, 1.0].
        Returns fallback if no known length is within tolerance.
        """
        best_delta = float("inf")
        best_known_m = self._pool_config.default_fallback_pool_length_m

        for known in self._pool_config.known_pool_lengths:
            delta = abs(pool_length_m - known.meters)
            if delta < best_delta:
                best_delta = delta
                best_known_m = known.meters
                best_tolerance = known.tolerance_m

        if best_delta <= best_tolerance:
            # Linear confidence: 1.0 at delta=0, 0.0 at delta=tolerance
            confidence = max(0.0, 1.0 - (best_delta / best_tolerance))
            return best_known_m, confidence

        # No match within any known pool's tolerance
        logger.warning(
            f"Pool length {pool_length_m:.3f}m doesn't match any known pool "
            f"(closest: {best_known_m}m, delta={best_delta:.3f}m). Using as-is."
        )
        return pool_length_m, 0.30

    # ── ID generation ─────────────────────────────────────────────────────────

    def _generate_activity_id(
        self,
        raw_fit_hash: str,
        activity_type: str,
        start_ts: datetime,
    ) -> str:
        """
        Generate a deterministic, human-readable activity_id.

        Format: {activity_type}_{YYYYMMDDTHHMMSS}_{hash8}
        Example: swim_20260220T143000_a1b2c3d4

        Deterministic: same FIT file always produces the same activity_id.
        """
        date_compact = start_ts.strftime("%Y%m%dT%H%M%S")
        hash_prefix = raw_fit_hash[:8]
        return f"{activity_type}_{date_compact}_{hash_prefix}"

    # ── Length building ───────────────────────────────────────────────────────

    def _build_lengths(
        self,
        raw_lengths: list[dict[str, Any]],
        activity_id: str,
        pool_length_m: float,
        activity_config_exists: bool,
    ) -> list[LengthModel]:
        """
        Convert raw FIT length dicts to LengthModel instances.

        distance_m is set to pool_length_m for active lengths, 0.0 for rest.
        Derived metrics (pace, swolf, dps) are left as None — filled by MetricEngine.
        """
        if not raw_lengths:
            return []

        lengths: list[LengthModel] = []
        provenance = build_passthrough_provenance(
            source_fields=["FIT length messages"],
            config_version=self._config.main.config_version,
        )

        for index, raw in enumerate(raw_lengths):
            length_number = index + 1
            is_active: bool = raw.get("is_active", True)

            # Distance: pool_length for active lengths, 0 for rest
            distance_m = pool_length_m if is_active else 0.0

            lengths.append(
                LengthModel(
                    length_id=f"{activity_id}_{length_number}",
                    activity_id=activity_id,
                    length_number=length_number,
                    is_active=is_active,
                    stroke_type=raw.get("stroke_type"),
                    distance_m=distance_m,
                    time_seconds=raw.get("time_seconds"),
                    stroke_count=raw.get("stroke_count"),
                    # Derived metrics — left None until MetricEngine runs (Phase 4)
                    pace_seconds_per_100m=None,
                    swolf=None,
                    dps_m=None,
                    hr_avg_bpm=None,
                    cadence=None,
                    raw_fields=raw.get("raw_fields", {}),
                    provenance=provenance,
                )
            )

        return lengths

    # ── HR sample building ────────────────────────────────────────────────────

    def _build_hr_samples(
        self,
        raw_hr_samples: list[dict[str, Any]],
        activity_id: str,
    ) -> list[dict[str, Any]]:
        """
        Convert raw HR sample dicts to hr_samples table row dicts.

        Attaches UTC timezone to timestamps. Generates sample_id.
        """
        result: list[dict[str, Any]] = []

        for raw in raw_hr_samples:
            timestamp = raw.get("timestamp")
            hr_bpm = raw.get("hr_bpm")

            if timestamp is None or hr_bpm is None:
                continue

            # Ensure timestamp is UTC-aware
            if isinstance(timestamp, datetime) and timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=timezone.utc)

            epoch_ms = int(timestamp.timestamp() * 1000)
            sample_id = f"{activity_id}_{epoch_ms}"

            result.append(
                {
                    "sample_id": sample_id,
                    "activity_id": activity_id,
                    "timestamp": timestamp,
                    "hr_bpm": hr_bpm,
                    "position_lat": raw.get("position_lat"),
                    "position_lon": raw.get("position_lon"),
                }
            )

        return result

    # ── Device metadata ───────────────────────────────────────────────────────

    def _build_device_id(self, device_metadata: dict[str, Any]) -> str | None:
        """Build a human-readable device identifier string."""
        manufacturer = device_metadata.get("manufacturer")
        product = device_metadata.get("product")
        serial = device_metadata.get("serial_number")

        parts = [p for p in [manufacturer, product, serial] if p]
        return "_".join(str(p) for p in parts) if parts else None

    # ── Numeric helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _safe_float(value: Any) -> float | None:
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _safe_int(value: Any) -> int | None:
        if value is None:
            return None
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return None
