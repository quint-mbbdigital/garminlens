"""
Personal Record tracker for GarminLens.

Finds best-ever values for key metrics and computes training streaks.
All "best" direction (higher or lower is better) comes from config/metrics/*.yaml.

See docs/ANALYTICS.md §pr-tracking.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

import duckdb
from loguru import logger

from garminlens.config.models import ConfigModel


@dataclass
class PRRecord:
    """A single personal record."""
    metric_id: str
    display_name: str
    value: float
    activity_id: str
    date: str
    unit: str
    is_current: bool = False    # True if this is also the most recent session's value
    stroke_type: str | None = None  # Non-None for per-stroke PRs (e.g. "freestyle")


@dataclass
class StreakRecord:
    """Training frequency streak."""
    current_streak_days: int        # Consecutive days with at least one session
    current_streak_sessions: int    # Sessions in the current streak
    longest_streak_days: int
    last_session_date: str | None
    sessions_this_week: int
    sessions_last_4_weeks: int


class PRTracker:
    """
    Tracks personal records and training streaks across all activities.

    Usage:
        tracker = PRTracker(conn, config)
        prs = tracker.get_all_prs("swim")
        streak = tracker.get_streak("swim")
    """

    def __init__(self, conn: duckdb.DuckDBPyConnection, config: ConfigModel) -> None:
        self._conn = conn
        self._config = config

    def get_pr(
        self,
        metric_id: str,
        activity_type: str,
    ) -> PRRecord | None:
        """
        Return the personal record for one metric.

        Args:
            metric_id: Must match a metric in config/metrics/*.yaml.
            activity_type: e.g. "swim".

        Returns:
            PRRecord if any data exists, else None.
        """
        metric_config = self._config.metrics.get(metric_id)
        if metric_config is None:
            return None

        higher_is_better = metric_config.higher_is_better
        if higher_is_better is None:
            return None  # No clear "best" direction

        order = "DESC" if higher_is_better else "ASC"

        row = self._conn.execute(
            f"""
            SELECT cm.value, cm.activity_id, a.start_ts
            FROM computed_metrics cm
            JOIN activities a ON a.activity_id = cm.activity_id
            WHERE cm.metric_id = ?
              AND a.activity_type = ?
              AND cm.value IS NOT NULL
            ORDER BY cm.value {order}
            LIMIT 1
            """,
            [metric_id, activity_type],
        ).fetchone()

        if row is None:
            return None

        # Check if this is also the most recent session
        latest_row = self._conn.execute(
            """
            SELECT cm.value
            FROM computed_metrics cm
            JOIN activities a ON a.activity_id = cm.activity_id
            WHERE cm.metric_id = ? AND a.activity_type = ?
              AND cm.value IS NOT NULL
            ORDER BY a.start_ts DESC LIMIT 1
            """,
            [metric_id, activity_type],
        ).fetchone()

        is_current = latest_row is not None and abs(float(latest_row[0]) - float(row[0])) < 0.001

        return PRRecord(
            metric_id=metric_id,
            display_name=metric_config.display_name,
            value=float(row[0]),
            activity_id=str(row[1]),
            date=str(row[2])[:10],
            unit=metric_config.unit,
            is_current=is_current,
        )

    def get_all_prs(self, activity_type: str) -> dict[str, PRRecord]:
        """
        Return PRs for all session metrics with a defined best direction,
        plus per-stroke PRs for stroke-sensitive metrics (SWOLF, pace).

        Keys for session PRs: metric_id (e.g. "active_distance_m").
        Keys for per-stroke PRs: "{metric_id}_{STROKE_TYPE}" (e.g. "median_swolf_FREESTYLE").
        """
        prs: dict[str, PRRecord] = {}
        for metric_id, mc in self._config.metrics.items():
            if mc.category == "session" and mc.higher_is_better is not None:
                pr = self.get_pr(metric_id, activity_type)
                if pr is not None:
                    prs[metric_id] = pr
        # Merge per-stroke PRs (these override if keys collide, but keys differ by design)
        prs.update(self.get_stroke_prs(activity_type))
        return prs

    def get_stroke_prs(self, activity_type: str) -> dict[str, PRRecord]:
        """
        Compute per-stroke PRs for metrics where stroke type matters.

        Currently computes per-stroke median SWOLF and median pace for each
        stroke type observed in the session data.

        Returns dict keyed by "{metric_id}_{STROKE_TYPE_UPPER}" so the full PR
        list can include e.g. "median_swolf_FREESTYLE" and "median_swolf_BREASTSTROKE"
        as separate records with human-readable displayNames.

        Raises:
            Nothing — any query failure is logged at WARNING and an empty dict returned.
        """
        activity_cfg = self._config.activities.activities.get(activity_type)
        if activity_cfg is None or not activity_cfg.supports_lengths:
            return {}

        length_table = activity_cfg.length_table

        # Define which metrics to compute per stroke type.
        # Each tuple: (metric_id, column_name_in_length_table, unit, base_display_name)
        stroke_metrics: list[tuple[str, str, str, str]] = [
            ("median_swolf", "swolf", "score", "SWOLF"),
            ("median_pace_per_100m", "pace_seconds_per_100m", "seconds/100m", "Pace"),
        ]

        prs: dict[str, PRRecord] = {}

        for metric_id, column, unit, base_display in stroke_metrics:
            metric_cfg = self._config.metrics.get(metric_id)
            if metric_cfg is None or metric_cfg.higher_is_better is None:
                continue

            order = "DESC" if metric_cfg.higher_is_better else "ASC"

            try:
                # Find the best session for each stroke type by computing median
                # of the relevant column across active lengths within each session.
                best_rows = self._conn.execute(
                    f"""
                    WITH session_stroke_medians AS (
                        SELECT
                            l.stroke_type,
                            l.activity_id,
                            a.start_ts,
                            MEDIAN(l.{column}) AS metric_value
                        FROM {length_table} l
                        JOIN activities a ON a.activity_id = l.activity_id
                        WHERE l.is_active = true
                          AND l.{column} IS NOT NULL
                          AND l.stroke_type IS NOT NULL
                          AND a.activity_type = ?
                        GROUP BY l.stroke_type, l.activity_id, a.start_ts
                    ),
                    ranked AS (
                        SELECT *,
                            ROW_NUMBER() OVER (
                                PARTITION BY stroke_type
                                ORDER BY metric_value {order}
                            ) AS rn
                        FROM session_stroke_medians
                    )
                    SELECT stroke_type, activity_id, start_ts, metric_value
                    FROM ranked
                    WHERE rn = 1
                    """,
                    [activity_type],
                ).fetchall()
            except Exception as exc:
                logger.warning(
                    f"Per-stroke PR query failed for metric '{metric_id}' "
                    f"in table '{length_table}': {exc}"
                )
                continue

            # Get the most recent session's activity_id per stroke type so we
            # can mark is_current correctly.
            try:
                recent_rows = self._conn.execute(
                    f"""
                    SELECT l.stroke_type, l.activity_id
                    FROM {length_table} l
                    JOIN activities a ON a.activity_id = l.activity_id
                    WHERE l.is_active = true
                      AND l.{column} IS NOT NULL
                      AND l.stroke_type IS NOT NULL
                      AND a.activity_type = ?
                    QUALIFY ROW_NUMBER() OVER (
                        PARTITION BY l.stroke_type
                        ORDER BY a.start_ts DESC
                    ) = 1
                    """,
                    [activity_type],
                ).fetchall()
                latest_by_stroke: dict[str, str] = {
                    str(row[0]): str(row[1]) for row in recent_rows
                }
            except Exception as exc:
                logger.warning(f"is_current lookup failed for stroke PRs ({metric_id}): {exc}")
                latest_by_stroke = {}

            for row in best_rows:
                stroke_type = str(row[0])
                activity_id = str(row[1])
                start_ts    = str(row[2])[:10]
                value       = float(row[3])

                # Key uses uppercase stroke type abbreviation for uniqueness
                key = f"{metric_id}_{stroke_type.upper()}"
                # Human-readable display name: "SWOLF — Freestyle"
                stroke_display = stroke_type.capitalize()
                display_name   = f"{base_display} \u2014 {stroke_display}"

                is_current = latest_by_stroke.get(stroke_type) == activity_id

                prs[key] = PRRecord(
                    metric_id=metric_id,
                    display_name=display_name,
                    value=value,
                    activity_id=activity_id,
                    date=start_ts,
                    unit=unit,
                    is_current=is_current,
                    stroke_type=stroke_type,
                )

        return prs

    def get_streak(self, activity_type: str) -> StreakRecord:
        """
        Compute training frequency and streak metrics.

        A "streak" is consecutive calendar weeks with at least one session.
        """
        rows = self._conn.execute(
            """
            SELECT start_ts FROM activities
            WHERE activity_type = ?
            ORDER BY start_ts DESC
            """,
            [activity_type],
        ).fetchall()

        if not rows:
            return StreakRecord(0, 0, 0, None, 0, 0)

        dates = [str(r[0])[:10] for r in rows]
        last_session = dates[0]

        today = date.today()
        one_week_ago   = today - timedelta(days=7)
        four_weeks_ago = today - timedelta(days=28)

        sessions_this_week   = sum(1 for d in dates if d >= str(one_week_ago))
        sessions_last_4weeks = sum(1 for d in dates if d >= str(four_weeks_ago))

        # Consecutive-days streak ending from the most recent session
        session_date_set = {datetime.fromisoformat(d).date() for d in dates}
        current_streak_days = 0
        check_date = datetime.fromisoformat(last_session).date()
        # Allow today or yesterday as the start of a streak
        if (today - check_date).days > 1:
            current_streak_days = 0
        else:
            while check_date in session_date_set:
                current_streak_days += 1
                check_date -= timedelta(days=1)

        current_streak_sessions = sum(
            1 for d in dates
            if (today - datetime.fromisoformat(d).date()).days <= current_streak_days
        )

        # Longest streak (scan all dates)
        sorted_dates = sorted(session_date_set)
        longest = 1
        run = 1
        for i in range(1, len(sorted_dates)):
            if (sorted_dates[i] - sorted_dates[i - 1]).days == 1:
                run += 1
                longest = max(longest, run)
            else:
                run = 1

        return StreakRecord(
            current_streak_days=current_streak_days,
            current_streak_sessions=current_streak_sessions,
            longest_streak_days=longest,
            last_session_date=last_session,
            sessions_this_week=sessions_this_week,
            sessions_last_4_weeks=sessions_last_4weeks,
        )
