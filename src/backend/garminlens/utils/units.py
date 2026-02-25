"""
Unit conversion utilities for GarminLens.

All conversions are driven by config/units.yaml (via UnitsConfig).
No numeric conversion factors are hard-coded in this file — they come from config.

Internal storage: SI units only (meters, seconds, bpm).
UI display: converted at render time using UnitConverter methods.

See docs/QUALITY_AND_NORMALIZATION.md §normalization-rules.
See docs/ARCHITECTURE.md §cross-cutting (Units section).
See docs/TECHNICAL_STANDARDS.md §6 (unit handling).
"""

from __future__ import annotations

import math

from garminlens.config.models import UnitsConfig


class UnitConverter:
    """
    Converts between unit systems using factors from config/units.yaml.

    Instantiate once with the loaded UnitsConfig and pass the instance to any
    module that needs unit conversion. Do not instantiate per-call.

    All methods are pure functions — no side effects, fully deterministic.
    """

    def __init__(self, units_config: UnitsConfig) -> None:
        """
        Args:
            units_config: Validated UnitsConfig loaded from config/units.yaml.
        """
        self._config = units_config
        self._conversions = units_config.conversions

    # ── Distance conversions ──────────────────────────────────────────────────

    def yards_to_meters(self, yards: float) -> float:
        """
        Convert a distance in yards to meters.

        Args:
            yards: Distance in yards (positive float).

        Returns:
            Distance in meters.
        """
        return yards * self._conversions.yards_to_meters

    def meters_to_yards(self, meters: float) -> float:
        """
        Convert a distance in meters to yards.

        Args:
            meters: Distance in meters (positive float).

        Returns:
            Distance in yards.
        """
        return meters * self._conversions.meters_to_yards

    def pool_length_yards_to_meters(self, yards: float) -> float:
        """
        Convert a pool length in yards to meters (same as yards_to_meters).

        Provided as a named alias for clarity in pool-inference code paths.

        Args:
            yards: Pool length in yards (e.g. 25.0 for a SCY pool).

        Returns:
            Pool length in meters (e.g. 22.86 for 25y).
        """
        return self.yards_to_meters(yards)

    def kilometers_to_meters(self, kilometers: float) -> float:
        """Convert kilometers to meters."""
        return kilometers * self._conversions.kilometers_to_meters

    def miles_to_meters(self, miles: float) -> float:
        """Convert miles to meters."""
        return miles * self._conversions.miles_to_meters

    # ── Pace conversions ──────────────────────────────────────────────────────

    def seconds_per_100m_to_pace_string(
        self,
        seconds_per_100m: float,
        unit_system: str = "meters",
    ) -> str:
        """
        Format a pace value (seconds/100m) as a human-readable string.

        Converts the raw float to a "M:SS/100m" or "M:SS/100y" display string
        using the format template from config/units.yaml#display.pace.

        Args:
            seconds_per_100m: Pace in seconds per 100 meters.
            unit_system: "meters" or "yards". Selects the format template.

        Returns:
            Formatted pace string, e.g. "1:35/100m" for 95 seconds.
        """
        if seconds_per_100m <= 0 or not math.isfinite(seconds_per_100m):
            return "--:--"

        total_seconds = int(round(seconds_per_100m))
        minutes = total_seconds // 60
        seconds = total_seconds % 60

        template = self._config.display.pace.get(unit_system, "{min}:{sec}/100m")
        return template.replace("{min}", str(minutes)).replace("{sec}", f"{seconds:02d}")

    def pace_string_to_seconds_per_100m(self, pace_string: str) -> float:
        """
        Parse a "M:SS" or "M:SS/100m" pace string to seconds per 100m.

        Args:
            pace_string: Formatted pace string, e.g. "1:35" or "1:35/100m".

        Returns:
            Pace in seconds per 100m.

        Raises:
            ValueError: If the string cannot be parsed as a valid pace.
        """
        # Strip any /unit suffix (e.g. "/100m", "/100y")
        clean = pace_string.split("/")[0].strip()
        parts = clean.split(":")
        if len(parts) != 2:
            raise ValueError(
                f"Cannot parse pace string {pace_string!r}. "
                f"Expected format 'M:SS' or 'M:SS/100m'."
            )
        try:
            minutes = int(parts[0])
            seconds = int(parts[1])
        except ValueError as parse_error:
            raise ValueError(
                f"Non-integer components in pace string {pace_string!r}"
            ) from parse_error

        if seconds < 0 or seconds >= 60:
            raise ValueError(
                f"Seconds component must be 0–59, got {seconds} in {pace_string!r}"
            )

        return float(minutes * 60 + seconds)

    def pace_meters_to_yards(self, seconds_per_100m: float) -> float:
        """
        Convert a pace from seconds/100m to seconds/100y.

        Args:
            seconds_per_100m: Pace in seconds per 100 meters.

        Returns:
            Pace in seconds per 100 yards.
        """
        # 100y = 91.44m, so pace_per_100y = pace_per_100m * (91.44 / 100)
        return seconds_per_100m * self._conversions.yards_to_meters

    # ── Duration formatting ───────────────────────────────────────────────────

    def seconds_to_duration_string(
        self,
        total_seconds: float,
        fmt: str = "short",
    ) -> str:
        """
        Format a duration in seconds as a human-readable string.

        Args:
            total_seconds: Duration in seconds.
            fmt: "short" → "M:SS" or "H:MM:SS"; "long" → "Xh Ym".

        Returns:
            Formatted duration string.
        """
        if not math.isfinite(total_seconds) or total_seconds < 0:
            return "--:--"

        total_int = int(round(total_seconds))
        hours = total_int // 3600
        minutes = (total_int % 3600) // 60
        seconds = total_int % 60

        display_config = self._config.display.duration

        if fmt == "long":
            template = display_config.get("long", "{hours}h {min}m")
            return (
                template
                .replace("{hours}", str(hours))
                .replace("{min}", str(minutes))
            )
        else:
            # "short" format: include hours only when >= 60 minutes
            if hours > 0:
                return f"{hours}:{minutes:02d}:{seconds:02d}"
            return f"{minutes}:{seconds:02d}"

    # ── Distance formatting ───────────────────────────────────────────────────

    def format_distance(self, meters: float, unit_system: str = "meters") -> str:
        """
        Format a distance for display.

        Args:
            meters: Distance in meters (canonical SI).
            unit_system: "meters" or "yards".

        Returns:
            Formatted string with unit suffix, e.g. "1500m" or "1640y".
        """
        display_config = self._config.display.distance

        if unit_system == "yards":
            yards = self.meters_to_yards(meters)
            template = display_config.get("yards", "{value}y")
            return template.replace("{value}", str(int(round(yards))))

        template = display_config.get("meters", "{value}m")
        return template.replace("{value}", str(int(round(meters))))

    # ── Pool inference helpers ────────────────────────────────────────────────

    def infer_unit_system_from_pool_length(self, pool_length_m: float) -> str:
        """
        Infer whether a pool uses yards or meters based on its canonical length.

        Uses the yards_to_meters conversion factor to check proximity to 25y (22.86m).
        This heuristic is only used when the device doesn't report unit preference.

        Args:
            pool_length_m: Pool length in meters (from DB or detection).

        Returns:
            "yards" if the pool length matches a standard yard pool, else "meters".
        """
        yards_25_in_meters = self.yards_to_meters(25.0)
        # If within 0.5m of 22.86m, it's almost certainly a 25-yard pool
        if abs(pool_length_m - yards_25_in_meters) < 0.5:
            return "yards"
        return "meters"
