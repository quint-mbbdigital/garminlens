"""
Experiment engine for GarminLens — Karpathy-style weekly trackers.

Loads experiment templates from config/experiments/templates/*.yaml and
scores each calendar week against the declared targets and scoring weights.

See docs/EXPERIMENTS_AND_COMPARISON.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import yaml
import duckdb
from loguru import logger

from garminlens.config.models import ConfigModel


@dataclass
class ExperimentWeekRow:
    """One row in a Karpathy-style weekly experiment table."""
    week_number: int                        # 1 = oldest shown
    week_start: str                         # ISO date of Monday
    week_end: str                           # ISO date of Sunday
    sessions: int                           # Number of sessions that week
    metrics: dict[str, float | None]        # metric_id → session-median value for week
    score: float | None                     # 0–100 composite score
    targets_met: list[str]                  # metric_ids that hit their target
    is_current_week: bool


@dataclass
class ExperimentConfig:
    """Loaded experiment template."""
    id: str
    display_name: str
    description: str
    activity_type: str
    weeks_to_show: int
    targets: dict[str, Any]
    scoring: dict[str, float]               # metric_id → weight (must sum to 1.0)
    display: dict[str, Any]


class ExperimentEngine:
    """
    Loads experiment templates and scores weekly data against them.

    Usage:
        engine = ExperimentEngine(conn, config)
        experiments = engine.load_experiments()
        rows = engine.get_weekly_rows("default_swim_weekly", "swim")
    """

    def __init__(self, conn: duckdb.DuckDBPyConnection, config: ConfigModel) -> None:
        self._conn = conn
        self._config = config
        self._templates_dir = (
            Path(__file__).parent.parent.parent.parent.parent
            / "config"
            / "experiments"
            / "templates"
        )

    def load_experiments(self) -> list[ExperimentConfig]:
        """Load all YAML templates from config/experiments/templates/."""
        experiments: list[ExperimentConfig] = []
        if not self._templates_dir.exists():
            logger.warning(f"Experiments templates dir not found: {self._templates_dir}")
            return experiments

        for yaml_file in sorted(self._templates_dir.glob("*.yaml")):
            try:
                with yaml_file.open() as f:
                    raw = yaml.safe_load(f)
                experiments.append(
                    ExperimentConfig(
                        id=raw["id"],
                        display_name=raw["display_name"],
                        description=raw.get("description", ""),
                        activity_type=raw.get("activity_type", "swim"),
                        weeks_to_show=raw.get("date_window", {}).get("weeks", 8),
                        targets=raw.get("targets", {}),
                        scoring=raw.get("scoring", {}),
                        display=raw.get("display", {}),
                    )
                )
                logger.debug(f"Loaded experiment template: {raw['id']}")
            except Exception as load_error:
                logger.warning(f"Failed to load experiment template {yaml_file}: {load_error}")

        return experiments

    def create_from_template(
        self,
        template_id: str,
        start_date: date | None = None,
        custom_id: str | None = None,
    ) -> Path:
        """
        Instantiate a new experiment YAML from an existing template.

        Copies the template YAML to a new file in the same templates directory,
        assigning a unique ID and optionally anchoring the date window.

        Args:
            template_id: id field of an existing experiment template.
            start_date: Optional fixed start date. If provided, date_window.type
                        is set to "fixed" with calculated end_date.
            custom_id: Override the generated experiment id. Defaults to
                       f"{template_id}_{start_date or today}".

        Returns:
            Path to the newly created YAML file.

        Raises:
            ValueError: If template_id is not found.
        """
        experiments = self.load_experiments()
        source = next((e for e in experiments if e.id == template_id), None)
        if source is None:
            raise ValueError(f"Template {template_id!r} not found. Available: {[e.id for e in experiments]}")

        today = date.today()
        anchor = start_date or today
        new_id = custom_id or f"{template_id}_{anchor.strftime('%Y%m%d')}"

        # Build the new YAML content
        raw: dict[str, Any] = {
            "config_version": "1.0",
            "id": new_id,
            "display_name": f"{source.display_name} ({anchor.strftime('%b %Y')})",
            "description": source.description,
            "activity_type": source.activity_type,
            "date_window": {
                "type": "fixed",
                "weeks": source.weeks_to_show,
                "start_date": str(anchor),
                "end_date": str(anchor + timedelta(weeks=source.weeks_to_show)),
            },
            "targets": source.targets,
            "scoring": source.scoring,
            "display": source.display,
        }

        out_path = self._templates_dir / f"{new_id}.yaml"
        with out_path.open("w") as f:
            yaml.dump(raw, f, sort_keys=False, allow_unicode=True)

        logger.info(f"Created experiment from template {template_id!r} → {out_path.name}")
        return out_path

    def get_weekly_rows(
        self,
        experiment_id: str,
        activity_type: str,
    ) -> list[ExperimentWeekRow]:
        """
        Return weekly rows for an experiment, newest-first.

        Args:
            experiment_id: Must match the id field in a template YAML.
            activity_type: e.g. "swim".

        Returns:
            List of ExperimentWeekRow sorted newest first, up to weeks_to_show.
        """
        experiments = self.load_experiments()
        template = next((e for e in experiments if e.id == experiment_id), None)
        if template is None:
            logger.warning(f"Experiment template not found: {experiment_id!r}")
            return []

        rows = self._build_rows(template, activity_type)
        return rows

    def _build_rows(
        self, template: ExperimentConfig, activity_type: str
    ) -> list[ExperimentWeekRow]:
        today = date.today()
        # Start on the Monday of the current week
        monday = today - timedelta(days=today.weekday())

        result: list[ExperimentWeekRow] = []

        for week_offset in range(template.weeks_to_show):
            week_start = monday - timedelta(weeks=week_offset)
            week_end   = week_start + timedelta(days=6)
            is_current = week_offset == 0

            week_start_str = str(week_start)
            week_end_str   = str(week_end)

            # Find activities in this week
            act_rows = self._conn.execute(
                """
                SELECT activity_id FROM activities
                WHERE activity_type = ?
                  AND CAST(start_ts AS DATE) >= CAST(? AS DATE)
                  AND CAST(start_ts AS DATE) <= CAST(? AS DATE)
                ORDER BY start_ts
                """,
                [activity_type, week_start_str, week_end_str],
            ).fetchall()

            session_ids = [r[0] for r in act_rows]
            sessions = len(session_ids)

            # Compute per-metric medians for the week
            metrics: dict[str, float | None] = {}
            if session_ids:
                placeholders = ",".join("?" * len(session_ids))
                for metric_id in template.scoring:
                    metric_rows = self._conn.execute(
                        f"""
                        SELECT value FROM computed_metrics
                        WHERE metric_id = ?
                          AND activity_id IN ({placeholders})
                          AND value IS NOT NULL
                        ORDER BY value
                        """,
                        [metric_id] + session_ids,
                    ).fetchall()
                    vals = [float(r[0]) for r in metric_rows]
                    if vals:
                        n = len(vals)
                        metrics[metric_id] = (vals[n // 2 - 1] + vals[n // 2]) / 2 if n % 2 == 0 else vals[n // 2]
                    else:
                        metrics[metric_id] = None

                # Distance and session count targets (not from computed_metrics)
                metrics["sessions_per_week"] = float(sessions)
                total_dist = self._conn.execute(
                    f"SELECT SUM(distance_m) FROM activities WHERE activity_id IN ({placeholders})",
                    session_ids,
                ).fetchone()
                metrics["min_distance_per_week_m"] = float(total_dist[0] or 0)

            else:
                for k in template.scoring:
                    metrics[k] = None

            score = _compute_score(metrics, template.scoring, template.targets)
            targets_met = _check_targets(metrics, template.targets)

            result.append(ExperimentWeekRow(
                week_number=template.weeks_to_show - week_offset,
                week_start=week_start_str,
                week_end=week_end_str,
                sessions=sessions,
                metrics=metrics,
                score=score,
                targets_met=targets_met,
                is_current_week=is_current,
            ))

        result.reverse()  # Return oldest-first for chart ordering
        return result


# ── Helpers ───────────────────────────────────────────────────────────────────


def _compute_score(
    metrics: dict[str, float | None],
    weights: dict[str, float],
    targets: dict[str, Any],
) -> float | None:
    """
    Weighted score 0–100 based on how close metrics are to their targets.

    Only metrics with an explicit, non-null target in the config contribute to
    the score. Metrics without a target are skipped entirely — they do not
    receive free credit. This prevents the score from being trivially 100 when
    targets are not configured.

    Returns None when no data is available or no targets are configured.
    """
    if not any(v is not None for v in metrics.values()):
        return None

    scored_weight = 0.0
    score = 0.0

    for metric_id, weight in weights.items():
        value = metrics.get(metric_id)
        if value is None:
            continue
        target = targets.get(metric_id)
        if target is None:
            # No target configured — skip this metric entirely
            continue
        target_f = float(target)
        # Ratio score: how close is the actual value to the target?
        # Assumes higher-is-better for all scored metrics (lower-is-better
        # metrics such as median_swolf should have their targets set to null
        # in the experiment template until directional scoring is implemented).
        ratio = min(float(value) / target_f, 1.0) if target_f > 0 else 1.0
        score += weight * ratio * 100.0
        scored_weight += weight

    if scored_weight <= 0:
        return None  # No targets were configured → no meaningful score

    # Normalize to the weight of the scored subset so the scale stays 0–100
    return round(score / scored_weight, 1)


def _check_targets(
    metrics: dict[str, float | None],
    targets: dict[str, Any],
) -> list[str]:
    """Return list of target keys that were met."""
    met: list[str] = []
    target_map = {
        "sessions_per_week": targets.get("sessions_per_week"),
        "min_distance_per_week_m": targets.get("min_distance_per_week_m"),
    }
    for key, target_value in target_map.items():
        if target_value is None:
            continue
        actual = metrics.get(key)
        if actual is not None and actual >= float(target_value):
            met.append(key)
    return met
