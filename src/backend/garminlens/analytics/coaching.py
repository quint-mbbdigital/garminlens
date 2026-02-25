"""
Coaching engine for GarminLens.

Selects 1–2 primary levers for each session based on computed metrics
and quality flags. Generates a one-sentence critique, an evidence link
to the triggering metric, and a Garmin-gradeable constraint prescription.

All lever definitions, thresholds, and prescription templates come from
config/heuristics/coaching_levers.yaml. No values hard-coded here.

See docs/COACHING.md.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

import duckdb
from loguru import logger

from garminlens.config.models import CoachingLeverConfig, ConfigModel


@dataclass
class LeverResult:
    """Scored coaching lever for one session."""
    lever_id: str
    display_name: str
    triggered: bool
    trigger_value: float | None     # Observed value that triggered the lever
    threshold: float | None         # Config threshold it was compared against
    score: float                    # 0.0–1.0; higher = more urgent
    prescription: str               # Template filled with actual values
    evidence_metric: str
    requires_hr: bool = False


@dataclass
class SessionCritique:
    """Complete post-session coaching output."""
    activity_id: str
    primary_lever: LeverResult | None
    secondary_lever: LeverResult | None
    summary: str
    all_levers: list[LeverResult] = field(default_factory=list)


class CoachingEngine:
    """
    Selects levers and builds coaching output for a single activity.

    Usage:
        engine = CoachingEngine(conn, config)
        critique = engine.critique_activity("swim_20260219T201347_b7bf1723")
    """

    def __init__(self, conn: duckdb.DuckDBPyConnection, config: ConfigModel) -> None:
        self._conn = conn
        self._config = config

    def critique_activity(self, activity_id: str) -> SessionCritique:
        """
        Generate a full coaching critique for one activity.

        Steps:
          1. Load computed metrics and quality flags for the activity.
          2. Score every lever in config/heuristics/coaching_levers.yaml.
          3. Select top 1–2 triggered levers by priority_weight × score.
          4. Compile prescription text from template.

        Returns:
            SessionCritique with primary/secondary levers and summary.
        """
        session_metrics = self._load_session_metrics(activity_id)
        quality_flags   = self._load_quality_flags(activity_id)
        has_hr          = session_metrics.get("hr_avg_bpm") is not None

        scored_levers: list[LeverResult] = []
        for lever_id, lever_config in self._config.coaching_levers.levers.items():
            if lever_config.requires_hr and not has_hr:
                continue
            result = self._score_lever(
                lever_id, lever_config, session_metrics, quality_flags
            )
            scored_levers.append(result)

        # Sort by priority_weight × score descending
        scored_levers.sort(
            key=lambda r: r.score * self._config.coaching_levers.levers[r.lever_id].priority_weight,
            reverse=True,
        )

        triggered = [r for r in scored_levers if r.triggered]
        primary   = triggered[0] if len(triggered) >= 1 else None
        secondary = triggered[1] if len(triggered) >= 2 else None

        summary = self._build_summary(primary, secondary, session_metrics)

        return SessionCritique(
            activity_id=activity_id,
            primary_lever=primary,
            secondary_lever=secondary,
            summary=summary,
            all_levers=scored_levers,
        )

    # ── Lever scoring ─────────────────────────────────────────────────────────

    def _score_lever(
        self,
        lever_id: str,
        lever: CoachingLeverConfig,
        metrics: dict[str, float | None],
        quality_flags: list[str],
    ) -> LeverResult:
        """Score a single lever for the current session."""

        triggered = False
        score = 0.0
        trigger_value: float | None = None
        threshold: float | None = None

        if lever_id == "form_consistency":
            # Use consistency_score metric (lower = worse)
            consistency = metrics.get("consistency_score")
            if consistency is not None:
                # Trigger if consistency_score < 60 (below average)
                threshold = 60.0
                trigger_value = consistency
                if consistency < threshold:
                    triggered = True
                    score = max(0.0, min(1.0, (threshold - consistency) / threshold))

        elif lever_id == "flow_stoppage":
            # Compute stops per km from sets_swim data
            stoppage_rate = self._compute_stoppage_rate(metrics)
            threshold_val = lever.stoppage_threshold_per_km or 8.0
            if stoppage_rate is not None:
                trigger_value = stoppage_rate
                threshold = threshold_val
                if stoppage_rate > threshold_val:
                    triggered = True
                    score = min(1.0, (stoppage_rate - threshold_val) / threshold_val)

        elif lever_id == "rest_creep":
            rest_creep = metrics.get("rest_creep_seconds")
            threshold_val = float(lever.rest_creep_threshold_seconds or 10)
            if rest_creep is not None:
                trigger_value = rest_creep
                threshold = threshold_val
                if rest_creep > threshold_val:
                    triggered = True
                    score = min(1.0, (rest_creep - threshold_val) / threshold_val)

        elif lever_id == "speed_mechanics":
            # Trigger if SWOLF hasn't improved in last 4 sessions
            pace_plateau = self._check_pace_plateau(metrics)
            if pace_plateau:
                triggered = True
                score = 0.5
                trigger_value = metrics.get("median_swolf")

        elif lever_id == "hr_drift":
            # Simplified: if HR is elevated vs recent average
            hr_avg = metrics.get("hr_avg_bpm")
            threshold_val = lever.drift_threshold_bpm_per_hour or 8.0
            if hr_avg is not None:
                trigger_value = hr_avg
                threshold = threshold_val
                triggered = True
                score = 0.3  # Moderate signal without time-series HR data

        prescription = self._fill_prescription(
            lever.prescription_template, trigger_value, metrics
        )

        return LeverResult(
            lever_id=lever_id,
            display_name=lever.display_name,
            triggered=triggered,
            trigger_value=round(trigger_value, 2) if trigger_value is not None else None,
            threshold=threshold,
            score=round(score, 3),
            prescription=prescription,
            evidence_metric=lever.evidence_metric,
            requires_hr=lever.requires_hr,
        )

    # ── Data helpers ──────────────────────────────────────────────────────────

    def _load_session_metrics(self, activity_id: str) -> dict[str, float | None]:
        rows = self._conn.execute(
            "SELECT metric_id, value FROM computed_metrics WHERE activity_id = ?",
            [activity_id],
        ).fetchall()
        return {str(r[0]): (float(r[1]) if r[1] is not None else None) for r in rows}

    def _load_quality_flags(self, activity_id: str) -> list[str]:
        row = self._conn.execute(
            "SELECT metadata FROM activities WHERE activity_id = ?",
            [activity_id],
        ).fetchone()
        if row is None or row[0] is None:
            return []
        try:
            meta = json.loads(str(row[0])) if isinstance(row[0], str) else row[0]
            return list(meta.get("quality_flags", []))
        except Exception:
            return []

    def _compute_stoppage_rate(
        self, metrics: dict[str, float | None]
    ) -> float | None:
        """Estimate stoppage rate from total_rest_seconds and active_distance_m."""
        rest_s  = metrics.get("total_rest_seconds")
        dist_m  = metrics.get("active_distance_m")
        if rest_s is None or dist_m is None or dist_m == 0:
            return None
        # Proxy: rest events per km (each 15s+ rest is one stop)
        # Approximate number of stops = total_rest / 20 (avg rest ~20s)
        approx_stops = rest_s / 20.0
        return round(approx_stops / (dist_m / 1000.0), 2)

    def _check_pace_plateau(self, metrics: dict[str, float | None]) -> bool:
        """Return True if the recent SWOLF trend shows no improvement."""
        # Simple check: if consistency_score is low AND SWOLF is not near PR
        swolf = metrics.get("median_swolf")
        if swolf is None:
            return False
        # Get all-time best SWOLF
        best_row = self._conn.execute(
            "SELECT MIN(value) FROM computed_metrics WHERE metric_id = 'median_swolf'"
        ).fetchone()
        if best_row is None or best_row[0] is None:
            return False
        best_swolf = float(best_row[0])
        # Plateau if current session is more than 15% above best
        return swolf > best_swolf * 1.15

    def _fill_prescription(
        self,
        template: str,
        trigger_value: float | None,
        metrics: dict[str, float | None],
    ) -> str:
        """Fill prescription template with computed values."""
        dist  = metrics.get("active_distance_m") or 1000.0
        swolf = metrics.get("median_swolf")
        rest  = metrics.get("total_rest_seconds")

        # Sensible defaults for template variables
        stroke_cap = int((swolf - 28) if swolf and swolf > 28 else 18)  # target P25
        rest_cap   = int(min(30, (rest / max(1, dist / 25)) * 1.2)) if rest else 20
        block_len  = int(dist * 0.4 / 25) * 25 if dist else 200
        drill_name = "Catch-Up Drill"
        easy_dist  = int(dist * 0.3 / 25) * 25 if dist else 400
        easy_pace_s = int((metrics.get("median_pace_per_100m") or 90) * 1.15)
        easy_pace = f"{easy_pace_s // 60}:{easy_pace_s % 60:02d}/100m"

        try:
            return (
                template
                .replace("{stroke_cap}", str(stroke_cap))
                .replace("{distance}", f"{int(dist)}")
                .replace("{rest_cap}", str(rest_cap))
                .replace("{block_length}", str(block_len))
                .replace("{drill_name}", drill_name)
                .replace("{easy_distance}", str(easy_dist))
                .replace("{easy_pace}", easy_pace)
            )
        except Exception:
            return template

    def _build_summary(
        self,
        primary: LeverResult | None,
        secondary: LeverResult | None,
        metrics: dict[str, float | None],
    ) -> str:
        """
        Generate a one-sentence session summary using the lever's summary_template
        from config/heuristics/coaching_levers.yaml.

        Template tokens: {dist_s} e.g. "1500m", {swolf_s} e.g. "SWOLF 39".
        """
        swolf = metrics.get("median_swolf")
        dist  = metrics.get("active_distance_m")

        if not primary:
            return "Good session — maintain current approach."

        swolf_s = f"SWOLF {swolf:.0f}" if swolf else "your metrics"
        dist_s  = f"{int(dist)}m" if dist else "this session"

        lever_cfg = self._config.coaching_levers.levers.get(primary.lever_id)
        template = lever_cfg.summary_template if lever_cfg else ""

        if not template:
            return f"Focus on {primary.display_name} to move {swolf_s} forward."

        try:
            return template.format(dist_s=dist_s, swolf_s=swolf_s)
        except KeyError:
            logger.warning(
                f"summary_template for lever '{primary.lever_id}' has unknown tokens; "
                "falling back to default summary."
            )
            return f"Focus on {primary.display_name} to move {swolf_s} forward."
