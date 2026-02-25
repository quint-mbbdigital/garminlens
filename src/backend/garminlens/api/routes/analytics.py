"""GET /analytics/trends, /analytics/prs, /analytics/streak, /analytics/compare, /analytics/quality, /analytics/clusters"""
from __future__ import annotations
import json
from collections import defaultdict
from fastapi import APIRouter, HTTPException, Query, Request
from garminlens.api.schemas import (
    TrendSeriesResponse, TrendPointResponse, PRRecordResponse, StreakResponse,
    CompareResponse, MetricDiffEntryResponse,
    QualityDashboardResponse, QualityFlagSummaryResponse,
    ClusterResponse,
)
from garminlens.analytics import TrendsComputer, PRTracker

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/trends", response_model=list[TrendSeriesResponse])
def get_trends(
    request: Request,
    activity_type: str = Query("swim"),
) -> list[TrendSeriesResponse]:
    """Rolling 7/14/28d trends for all trendable session metrics."""
    tc     = TrendsComputer(request.app.state.conn.cursor(), request.app.state.config)
    series = tc.get_all_trendable_series(activity_type)
    return [
        TrendSeriesResponse(
            metric_id=s.metric_id,
            display_name=s.display_name,
            unit=s.unit,
            points=[TrendPointResponse(date=p.date, value=p.value, activity_id=p.activity_id, ci_lower=p.ci_lower, ci_upper=p.ci_upper) for p in s.points],
            rolling_7d=s.rolling_7d,
            rolling_14d=s.rolling_14d,
            rolling_28d=s.rolling_28d,
            latest_value=s.latest_value,
            delta_28d=s.delta_28d,
        )
        for s in series
    ]


@router.get("/trends/{metric_id}", response_model=TrendSeriesResponse)
def get_trend_for_metric(
    metric_id: str,
    request: Request,
    activity_type: str = Query("swim"),
) -> TrendSeriesResponse:
    """Rolling trend for a single metric."""
    tc = TrendsComputer(request.app.state.conn.cursor(), request.app.state.config)
    s  = tc.get_trend_series(metric_id, activity_type)
    return TrendSeriesResponse(
        metric_id=s.metric_id,
        display_name=s.display_name,
        unit=s.unit,
        points=[TrendPointResponse(date=p.date, value=p.value, activity_id=p.activity_id, ci_lower=p.ci_lower, ci_upper=p.ci_upper) for p in s.points],
        rolling_7d=s.rolling_7d,
        rolling_14d=s.rolling_14d,
        rolling_28d=s.rolling_28d,
        latest_value=s.latest_value,
        delta_28d=s.delta_28d,
    )


@router.get("/prs", response_model=dict[str, PRRecordResponse])
def get_prs(
    request: Request,
    activity_type: str = Query("swim"),
) -> dict[str, PRRecordResponse]:
    """Personal records for all metrics with a defined best direction."""
    tracker = PRTracker(request.app.state.conn.cursor(), request.app.state.config)
    prs     = tracker.get_all_prs(activity_type)
    return {
        mid: PRRecordResponse(
            metric_id=pr.metric_id,
            display_name=pr.display_name,
            value=pr.value,
            activity_id=pr.activity_id,
            date=pr.date,
            unit=pr.unit,
            is_current=pr.is_current,
            stroke_type=pr.stroke_type,
        )
        for mid, pr in prs.items()
    }


@router.get("/streak", response_model=StreakResponse)
def get_streak(
    request: Request,
    activity_type: str = Query("swim"),
) -> StreakResponse:
    """Training frequency and streak metrics."""
    tracker = PRTracker(request.app.state.conn.cursor(), request.app.state.config)
    s       = tracker.get_streak(activity_type)
    return StreakResponse(
        current_streak_days=s.current_streak_days,
        current_streak_sessions=s.current_streak_sessions,
        longest_streak_days=s.longest_streak_days,
        last_session_date=s.last_session_date,
        sessions_this_week=s.sessions_this_week,
        sessions_last_4_weeks=s.sessions_last_4_weeks,
    )


@router.get("/compare", response_model=CompareResponse)
def compare_activities(
    request: Request,
    activity_a: str = Query(..., description="Activity ID for session A"),
    activity_b: str = Query(..., description="Activity ID for session B"),
) -> CompareResponse:
    """
    Return a structured metric diff between two activities.

    Computes delta for every session-category metric that has a value in both
    activities. Fully config-driven — metric list comes from config.metrics, not
    a hardcoded whitelist.
    """
    conn   = request.app.state.conn
    config = request.app.state.config

    # Verify both activities exist
    for act_id in (activity_a, activity_b):
        result = conn.execute(
            "SELECT activity_id, start_ts FROM activities WHERE activity_id = ?",
            [act_id],
        )
        row = result.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Activity not found: {act_id}")

    # Fetch computed metrics for both activities using fetchall() pattern (no pyarrow)
    def _load_metrics(act_id: str) -> dict[str, float]:
        result = conn.execute(
            "SELECT metric_id, value FROM computed_metrics WHERE activity_id = ? AND value IS NOT NULL",
            [act_id],
        )
        cols = [d[0] for d in result.description]
        rows = result.fetchall()
        return {r[cols.index("metric_id")]: r[cols.index("value")] for r in rows}

    metrics_a = _load_metrics(activity_a)
    metrics_b = _load_metrics(activity_b)

    # Build header strings from activity start_ts
    def _header(act_id: str) -> str:
        result = conn.execute(
            "SELECT start_ts, distance_m FROM activities WHERE activity_id = ?",
            [act_id],
        )
        row = result.fetchone()
        if row is None:
            return act_id
        ts = str(row[0])[:10]  # "YYYY-MM-DD"
        dist = row[1]
        dist_str = f"{int(dist)}m" if dist is not None else ""
        return f"{ts} {dist_str}".strip()

    header_a = _header(activity_a)
    header_b = _header(activity_b)

    # Compute diffs — only session-category metrics, config-driven
    diffs: list[MetricDiffEntryResponse] = []
    for metric_id, mc in config.metrics.items():
        if mc.category != "session":
            continue
        val_a = metrics_a.get(metric_id)
        val_b = metrics_b.get(metric_id)
        if val_a is None and val_b is None:
            continue
        delta = (val_b - val_a) if (val_a is not None and val_b is not None) else None
        improved: bool | None = None
        if delta is not None and mc.higher_is_better is not None:
            improved = (delta > 0) if mc.higher_is_better else (delta < 0)
        diffs.append(MetricDiffEntryResponse(
            metric_id=metric_id,
            display_name=mc.display_name,
            unit=mc.unit,
            value_a=val_a,
            value_b=val_b,
            delta=delta,
            improved=improved,
        ))

    return CompareResponse(
        activity_id_a=activity_a,
        activity_id_b=activity_b,
        header_a=header_a,
        header_b=header_b,
        diffs=diffs,
    )


@router.get("/quality", response_model=QualityDashboardResponse)
def get_quality_dashboard(
    request: Request,
    activity_type: str = Query("swim"),
) -> QualityDashboardResponse:
    """
    Return aggregated quality flag report across all activities.

    Parses metadata JSON in Python (not DuckDB) to avoid JSON extract syntax variance.
    Guards for null/missing metadata gracefully.
    """
    conn = request.app.state.conn

    result = conn.execute(
        "SELECT activity_id, metadata FROM activities WHERE activity_type = ?",
        [activity_type],
    )
    rows = result.fetchall()

    total_activities = len(rows)
    # flag → list of activity_ids with that flag
    flag_to_ids: dict[str, list[str]] = defaultdict(list)
    activities_with_flags: set[str] = set()

    for row in rows:
        act_id, metadata_raw = row[0], row[1]
        if metadata_raw is None:
            continue
        # metadata may come back as a dict already (DuckDB STRUCT) or as a JSON string
        if isinstance(metadata_raw, str):
            try:
                metadata = json.loads(metadata_raw)
            except (json.JSONDecodeError, ValueError):
                continue
        elif isinstance(metadata_raw, dict):
            metadata = metadata_raw
        else:
            continue

        flags = metadata.get("quality_flags")
        if not flags or not isinstance(flags, list):
            continue
        for flag in flags:
            if isinstance(flag, str) and flag:
                flag_to_ids[flag].append(act_id)
                activities_with_flags.add(act_id)

    flag_severity_map = request.app.state.config.quality_flags.flag_severity
    flag_summaries = [
        QualityFlagSummaryResponse(
            flag=flag,
            count=len(ids),
            activity_ids=ids,
            severity=flag_severity_map.get(flag, "medium"),
        )
        for flag, ids in sorted(flag_to_ids.items(), key=lambda x: -len(x[1]))
    ]

    return QualityDashboardResponse(
        total_activities=total_activities,
        activities_with_flags=len(activities_with_flags),
        flag_summaries=flag_summaries,
    )


@router.get("/clusters", response_model=ClusterResponse)
def get_clusters(
    request: Request,
    activity_type: str = Query("swim"),
) -> ClusterResponse:
    """
    Cluster sessions by style using weighted k-means on computed session metrics.

    Returns an empty response when clustering is disabled or there are insufficient
    sessions (fewer than config.analytics.clustering.min_sessions_to_cluster).
    """
    from garminlens.analytics.clustering import SessionClusterer

    clusterer = SessionClusterer(
        request.app.state.conn.cursor(), request.app.state.config
    )
    result = clusterer.compute_clusters(activity_type)
    if result is None:
        return ClusterResponse()
    return ClusterResponse(
        cluster_map=result.cluster_map,
        cluster_labels=result.cluster_labels,
        cluster_colors=result.cluster_colors,
    )
