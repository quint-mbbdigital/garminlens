"""
Pydantic v2 response schemas for the GarminLens FastAPI layer.

Separate from DB models (garminlens.models) — these are API contracts.
All field names use camelCase for frontend compatibility.

See docs/EXTENDING_INTEGRATIONS.md §local-fastapi.
"""
from __future__ import annotations
from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict


def _camel(s: str) -> str:
    parts = s.split("_")
    return parts[0] + "".join(p.title() for p in parts[1:])


class _Base(BaseModel):
    model_config = ConfigDict(alias_generator=_camel, populate_by_name=True)


# ── Activities ────────────────────────────────────────────────────────────────

class ActivityResponse(_Base):
    activity_id: str
    activity_type: str
    start_ts: datetime
    end_ts: datetime | None = None
    duration_seconds: int | None = None
    distance_m: float | None = None
    device_id: str | None = None
    raw_fit_hash: str
    ingested_at: datetime
    schema_version: int
    metadata: dict[str, Any] = {}


# ── Lengths ───────────────────────────────────────────────────────────────────

class LengthResponse(_Base):
    length_id: str
    activity_id: str
    length_number: int
    is_active: bool
    stroke_type: str | None = None
    distance_m: float | None = None
    time_seconds: float | None = None
    stroke_count: int | None = None
    pace_seconds_per_100m: float | None = None
    swolf: float | None = None
    dps_m: float | None = None
    hr_avg_bpm: float | None = None
    cadence: float | None = None
    provenance: dict[str, Any] | None = None


# ── Sets ──────────────────────────────────────────────────────────────────────

class SetResponse(_Base):
    set_id: str
    activity_id: str
    set_number: int
    label: str
    length_count: int
    total_distance_m: float
    total_time_seconds: float
    rest_seconds: float
    avg_pace: float | None = None
    avg_swolf: float | None = None
    stroke_mix: dict[str, Any] = {}


# ── Metrics ───────────────────────────────────────────────────────────────────

class MetricValueResponse(_Base):
    metric_id: str
    display_name: str
    value: float | None = None
    value_json: dict[str, Any] | list[Any] | None = None
    unit: str
    category: str
    computed_at: datetime
    provenance: dict[str, Any] = {}


# ── Ingest ────────────────────────────────────────────────────────────────────

class IngestResponse(_Base):
    activity_id: str | None = None
    source_path: str
    status: str
    quality_flags: list[str] = []
    elapsed_seconds: float
    message: str | None = None
    metadata: dict[str, Any] = {}


# ── Analytics ─────────────────────────────────────────────────────────────────

class TrendPointResponse(_Base):
    date: str
    value: float
    activity_id: str
    ci_lower: float | None = None   # Bayesian credible interval lower bound
    ci_upper: float | None = None   # Bayesian credible interval upper bound


class TrendSeriesResponse(_Base):
    metric_id: str
    display_name: str
    unit: str
    points: list[TrendPointResponse] = []
    rolling_7d: list[float | None] = []
    rolling_14d: list[float | None] = []
    rolling_28d: list[float | None] = []
    latest_value: float | None = None
    delta_28d: float | None = None


class PRRecordResponse(_Base):
    metric_id: str
    display_name: str
    value: float
    activity_id: str
    date: str
    unit: str
    is_current: bool = False
    stroke_type: str | None = None  # Non-None for per-stroke PRs (e.g. "freestyle")


class StreakResponse(_Base):
    current_streak_days: int
    current_streak_sessions: int
    longest_streak_days: int
    last_session_date: str | None = None
    sessions_this_week: int
    sessions_last_4_weeks: int


# ── Coaching ──────────────────────────────────────────────────────────────────

class LeverResultResponse(_Base):
    lever_id: str
    display_name: str
    triggered: bool
    trigger_value: float | None = None
    threshold: float | None = None
    score: float
    prescription: str
    evidence_metric: str


class CoachingCritiqueResponse(_Base):
    activity_id: str
    summary: str
    primary_lever: LeverResultResponse | None = None
    secondary_lever: LeverResultResponse | None = None
    all_levers: list[LeverResultResponse] = []


# ── Experiments ───────────────────────────────────────────────────────────────

class ExperimentWeekRowResponse(_Base):
    week_number: int
    week_start: str
    week_end: str
    sessions: int
    metrics: dict[str, float | None] = {}
    score: float | None = None
    targets_met: list[str] = []
    is_current_week: bool


class ExperimentSummaryResponse(_Base):
    id: str
    display_name: str
    description: str
    activity_type: str


# ── Notifications ─────────────────────────────────────────────────────────────

class NotificationResponse(_Base):
    notification_type: str
    message: str
    activity_id: str | None = None
    severity: str


# ── Config tokens ─────────────────────────────────────────────────────────────

class UITokensResponse(_Base):
    stroke_tokens: dict[str, Any]
    set_tokens: dict[str, Any]
    rest_token: dict[str, Any]
    themes: dict[str, Any]
    active_theme: str
    dashboard_metrics: list[dict[str, Any]] = []
    activity_type_tokens: dict[str, Any] = {}


class UILabelsResponse(_Base):
    locale: str
    labels: dict[str, Any]


# ── Metric catalog ─────────────────────────────────────────────────────────────

class MetricCatalogEntryResponse(_Base):
    metric_id: str
    display_name: str
    unit: str
    category: str
    trendable: bool
    higher_is_better: bool | None = None
    format_type: str | None = None


# ── Compare ───────────────────────────────────────────────────────────────────

class MetricDiffEntryResponse(_Base):
    metric_id: str
    display_name: str
    unit: str
    value_a: float | None = None
    value_b: float | None = None
    delta: float | None = None
    improved: bool | None = None


class CompareResponse(_Base):
    activity_id_a: str
    activity_id_b: str
    header_a: str
    header_b: str
    diffs: list[MetricDiffEntryResponse] = []


# ── Workout plan ──────────────────────────────────────────────────────────────

class WorkoutSetResponse(_Base):
    reps: int
    distance_m: float
    rest_seconds: float
    intensity: str
    stroke: str | None = None
    target_hint: str | None = None


class WorkoutPlanResponse(_Base):
    activity_id: str
    focus: str
    sets: list[WorkoutSetResponse] = []
    rationale: str = ""
    primary_stroke: str | None = None
    total_distance_m: float
    estimated_duration_minutes: int
    markdown: str = ""


# ── Session report ────────────────────────────────────────────────────────────

class SessionReportResponse(_Base):
    activity: ActivityResponse
    metrics: list[MetricValueResponse] = []
    lengths: list[LengthResponse] = []
    coaching: CoachingCritiqueResponse | None = None
    generated_at: str = ""


# ── Session style clusters ────────────────────────────────────────────────────

class ClusterResponse(_Base):
    cluster_map: dict[str, int] = {}
    cluster_labels: list[str] = []
    cluster_colors: list[str] = []


# ── Quality dashboard ─────────────────────────────────────────────────────────

class QualityFlagSummaryResponse(_Base):
    flag: str
    count: int
    activity_ids: list[str] = []
    severity: str = "medium"  # "high" | "medium" | "low"


class QualityDashboardResponse(_Base):
    total_activities: int
    activities_with_flags: int
    flag_summaries: list[QualityFlagSummaryResponse] = []
