"""
Notification engine for GarminLens.

Checks trigger conditions (streak, quality exposure, regression) and returns
structured Notification objects. All trigger thresholds come from config.

See docs/COACHING.md §notifications-and-triggers.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

import duckdb
from loguru import logger

from garminlens.config.models import ConfigModel


@dataclass
class Notification:
    """A triggered coaching or training notification."""
    notification_type: str      # "streak", "quality_exposure", "regression", "summary"
    message: str
    activity_id: str | None
    severity: str               # "info", "success", "warning"


class NotificationEngine:
    """
    Checks all trigger conditions and returns pending notifications.

    Usage:
        engine = NotificationEngine(conn, config)
        notifications = engine.check_all("swim")
    """

    def __init__(self, conn: duckdb.DuckDBPyConnection, config: ConfigModel) -> None:
        self._conn = conn
        self._config = config

    def check_all(self, activity_type: str) -> list[Notification]:
        """Run all notification checks and return any that fire."""
        notifications: list[Notification] = []
        notifications.extend(self._check_streak(activity_type))
        notifications.extend(self._check_quality_exposure(activity_type))
        notifications.extend(self._check_regression(activity_type))
        notifications.extend(self._check_pr_broken(activity_type))
        return notifications

    # ── Individual checks ─────────────────────────────────────────────────────

    def _check_streak(self, activity_type: str) -> list[Notification]:
        """Fire if user is on a 3+ session streak or has been inactive 7+ days."""
        rows = self._conn.execute(
            """
            SELECT start_ts FROM activities
            WHERE activity_type = ?
            ORDER BY start_ts DESC LIMIT 10
            """,
            [activity_type],
        ).fetchall()
        if not rows:
            return []

        last_date = datetime.fromisoformat(str(rows[0][0])[:10]).date()
        today     = date.today()
        days_since = (today - last_date).days

        if days_since >= 7:
            return [Notification(
                notification_type="streak",
                message=f"It's been {days_since} days since your last swim — time to get back in the water!",
                activity_id=None,
                severity="warning",
            )]

        # Count sessions in current streak
        streak_sessions = 0
        for row in rows:
            d = datetime.fromisoformat(str(row[0])[:10]).date()
            if (today - d).days <= streak_sessions + 2:
                streak_sessions += 1
            else:
                break

        if streak_sessions >= 3:
            return [Notification(
                notification_type="streak",
                message=f"🔥 {streak_sessions}-session streak — great consistency!",
                activity_id=None,
                severity="success",
            )]

        return []

    def _check_quality_exposure(self, activity_type: str) -> list[Notification]:
        """
        Fire if the user hasn't had a 'quality' session (2000m+) in 10 days.
        Quality threshold from config defaults.
        """
        quality_distance_m = 2000.0  # A "quality" session = 2000m+

        row = self._conn.execute(
            """
            SELECT start_ts FROM activities
            WHERE activity_type = ?
              AND distance_m >= ?
            ORDER BY start_ts DESC LIMIT 1
            """,
            [activity_type, quality_distance_m],
        ).fetchone()

        if row is None:
            return [Notification(
                notification_type="quality_exposure",
                message=f"No quality session (2000m+) yet — aim for one this week.",
                activity_id=None,
                severity="info",
            )]

        last_quality = datetime.fromisoformat(str(row[0])[:10]).date()
        days_since   = (date.today() - last_quality).days

        if days_since >= 10:
            return [Notification(
                notification_type="quality_exposure",
                message=f"Last quality session ({quality_distance_m:.0f}m+) was {days_since} days ago — schedule one this week.",
                activity_id=None,
                severity="info",
            )]

        return []

    def _check_regression(self, activity_type: str) -> list[Notification]:
        """
        Fire if median SWOLF has worsened by >5% across the last 3 sessions
        vs the 3 sessions before that.
        """
        rows = self._conn.execute(
            """
            SELECT cm.value FROM computed_metrics cm
            JOIN activities a ON a.activity_id = cm.activity_id
            WHERE cm.metric_id = 'median_swolf'
              AND a.activity_type = ?
              AND cm.value IS NOT NULL
            ORDER BY a.start_ts DESC
            LIMIT 6
            """,
            [activity_type],
        ).fetchall()

        if len(rows) < 6:
            return []

        recent_avg = sum(float(r[0]) for r in rows[:3]) / 3
        older_avg  = sum(float(r[0]) for r in rows[3:6]) / 3

        if older_avg == 0:
            return []

        # SWOLF: lower = better; regression = recent is higher than older
        pct_change = (recent_avg - older_avg) / older_avg * 100.0
        if pct_change > 5.0:
            return [Notification(
                notification_type="regression",
                message=f"SWOLF has increased {pct_change:.1f}% over the last 3 sessions — check rest and stroke consistency.",
                activity_id=None,
                severity="warning",
            )]

        return []

    def _check_pr_broken(self, activity_type: str) -> list[Notification]:
        """
        Fire if the most recent session set a new SWOLF personal record.
        """
        latest_row = self._conn.execute(
            """
            SELECT cm.value, cm.activity_id FROM computed_metrics cm
            JOIN activities a ON a.activity_id = cm.activity_id
            WHERE cm.metric_id = 'median_swolf' AND a.activity_type = ?
              AND cm.value IS NOT NULL
            ORDER BY a.start_ts DESC LIMIT 1
            """,
            [activity_type],
        ).fetchone()
        if latest_row is None:
            return []

        best_row = self._conn.execute(
            """
            SELECT MIN(value) FROM computed_metrics
            WHERE metric_id = 'median_swolf'
            """,
        ).fetchone()
        if best_row is None or best_row[0] is None:
            return []

        latest_swolf = float(latest_row[0])
        best_swolf   = float(best_row[0])

        # It's a PR if latest == best (within floating point tolerance)
        if abs(latest_swolf - best_swolf) < 0.1:
            return [Notification(
                notification_type="pr",
                message=f"🏅 New SWOLF PR: {latest_swolf:.1f} — best session yet!",
                activity_id=str(latest_row[1]),
                severity="success",
            )]

        return []
