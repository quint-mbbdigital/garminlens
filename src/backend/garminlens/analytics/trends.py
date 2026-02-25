"""
Rolling trend computation for GarminLens.

Reads computed_metrics joined with activities to produce time-ordered
metric series with rolling window averages.

Window sizes come from config/analytics.yaml#rolling_windows.
Only metrics flagged trendable: true in config/metrics/*.yaml are included.

See docs/ANALYTICS.md §rolling-trends.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

import duckdb
from loguru import logger

from garminlens.config.models import ConfigModel


@dataclass
class TrendPoint:
    """A single data point in a metric trend series."""
    date: str           # ISO-8601 date string (YYYY-MM-DD)
    value: float
    activity_id: str


@dataclass
class TrendSeries:
    """Rolling trend for one metric across all sessions."""
    metric_id: str
    display_name: str
    unit: str
    points: list[TrendPoint] = field(default_factory=list)
    rolling_7d: list[float | None] = field(default_factory=list)
    rolling_14d: list[float | None] = field(default_factory=list)
    rolling_28d: list[float | None] = field(default_factory=list)
    latest_value: float | None = None
    delta_28d: float | None = None    # Change from 28d ago to latest


class TrendsComputer:
    """
    Computes rolling metric trends from computed_metrics + activities tables.

    Usage:
        tc = TrendsComputer(conn, config)
        series = tc.get_trend_series("median_swolf", "swim")
        all_trends = tc.get_all_trendable_series("swim")
        summary = tc.get_trend_summary("swim")
    """

    def __init__(self, conn: duckdb.DuckDBPyConnection, config: ConfigModel) -> None:
        self._conn = conn
        self._config = config
        self._windows = config.analytics.rolling_windows

    def get_trend_series(
        self,
        metric_id: str,
        activity_type: str,
    ) -> TrendSeries:
        """
        Return the full time series for one metric with rolling averages.

        Args:
            metric_id: Metric ID from config/metrics/*.yaml.
            activity_type: e.g. "swim".

        Returns:
            TrendSeries with points sorted ascending by date.
        """
        metric_config = self._config.metrics.get(metric_id)
        if metric_config is None:
            logger.warning(f"Unknown metric_id {metric_id!r}")
            return TrendSeries(metric_id=metric_id, display_name=metric_id, unit="")

        rows = self._conn.execute(
            """
            SELECT a.start_ts, cm.value, a.activity_id
            FROM computed_metrics cm
            JOIN activities a ON a.activity_id = cm.activity_id
            WHERE cm.metric_id = ?
              AND a.activity_type = ?
              AND cm.value IS NOT NULL
            ORDER BY a.start_ts ASC
            """,
            [metric_id, activity_type],
        ).fetchall()

        if not rows:
            return TrendSeries(
                metric_id=metric_id,
                display_name=metric_config.display_name,
                unit=metric_config.unit,
            )

        points = [
            TrendPoint(
                date=str(r[0])[:10],
                value=float(r[1]),
                activity_id=str(r[2]),
            )
            for r in rows
        ]

        rolling_7  = _rolling_mean(points, self._windows.short)
        rolling_14 = _rolling_mean(points, self._windows.medium)
        rolling_28 = _rolling_mean(points, self._windows.long)

        latest = points[-1].value if points else None
        oldest_in_window = _value_n_days_ago(points, self._windows.long)
        delta_28d = (latest - oldest_in_window) if (latest is not None and oldest_in_window is not None) else None

        return TrendSeries(
            metric_id=metric_id,
            display_name=metric_config.display_name,
            unit=metric_config.unit,
            points=points,
            rolling_7d=rolling_7,
            rolling_14d=rolling_14,
            rolling_28d=rolling_28,
            latest_value=latest,
            delta_28d=delta_28d,
        )

    def get_all_trendable_series(self, activity_type: str) -> list[TrendSeries]:
        """Return TrendSeries for every metric marked trendable: true in config."""
        return [
            self.get_trend_series(mid, activity_type)
            for mid, mc in self._config.metrics.items()
            if mc.trendable and mc.category == "session"
        ]

    def get_trend_summary(self, activity_type: str) -> dict[str, Any]:
        """
        Return a compact summary dict for the dashboard KPI cards.

        Returns:
            Dict mapping metric_id → {latest, delta_28d, unit, display_name, sparkline}
        """
        summary: dict[str, Any] = {}
        for mid, mc in self._config.metrics.items():
            if not mc.trendable or mc.category != "session":
                continue
            series = self.get_trend_series(mid, activity_type)
            if series.latest_value is not None:
                summary[mid] = {
                    "display_name": mc.display_name,
                    "unit": mc.unit,
                    "latest": series.latest_value,
                    "delta_28d": series.delta_28d,
                    "higher_is_better": mc.higher_is_better,
                    "sparkline": [p.value for p in series.points[-14:]],
                }
        return summary


# ── Helpers ───────────────────────────────────────────────────────────────────


def _rolling_mean(points: list[TrendPoint], window_days: int) -> list[float | None]:
    """
    Compute a rolling calendar-day mean for each point.
    Window = points within the last window_days days, inclusive of current.
    """
    result: list[float | None] = []
    for i, point in enumerate(points):
        try:
            point_date = datetime.fromisoformat(point.date)
        except ValueError:
            result.append(None)
            continue
        cutoff = point_date - timedelta(days=window_days - 1)
        window_vals = [
            p.value for p in points[: i + 1]
            if datetime.fromisoformat(p.date) >= cutoff
        ]
        result.append(sum(window_vals) / len(window_vals) if window_vals else None)
    return result


def _value_n_days_ago(
    points: list[TrendPoint], n_days: int
) -> float | None:
    """Return the value of the point closest to n_days before the latest."""
    if not points:
        return None
    try:
        latest_date = datetime.fromisoformat(points[-1].date)
    except ValueError:
        return None
    target = latest_date - timedelta(days=n_days)
    closest = min(points, key=lambda p: abs(datetime.fromisoformat(p.date) - target), default=None)
    if closest is None:
        return None
    # Only return if it's within n_days/2 of the target
    if abs(datetime.fromisoformat(closest.date) - target) > timedelta(days=n_days / 2):
        return None
    return closest.value
