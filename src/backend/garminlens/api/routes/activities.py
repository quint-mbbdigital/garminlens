"""GET /activities, GET /activities/{activity_id}, GET /activities/{activity_id}/report"""
from __future__ import annotations
import json
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Query, Request
from garminlens.api.schemas import (
    ActivityResponse, LengthResponse, MetricValueResponse,
    CoachingCritiqueResponse, LeverResultResponse, SessionReportResponse,
)

router = APIRouter(prefix="/activities", tags=["activities"])


def _row_to_response(row: tuple) -> ActivityResponse:
    cols = ["activity_id","activity_type","start_ts","end_ts","duration_seconds",
            "distance_m","device_id","raw_fit_hash","ingested_at","schema_version","metadata"]
    d = dict(zip(cols, row))
    meta = d.get("metadata")
    if isinstance(meta, str):
        try:
            meta = json.loads(meta)
        except Exception:
            meta = {}
    d["metadata"] = meta or {}
    for ts_col in ("start_ts", "end_ts", "ingested_at"):
        v = d.get(ts_col)
        if isinstance(v, str):
            d[ts_col] = datetime.fromisoformat(v)
    return ActivityResponse(**d)


@router.get("", response_model=list[ActivityResponse])
def list_activities(
    request: Request,
    activity_type: str = Query("swim"),
    limit: int = Query(100, le=500),
    offset: int = Query(0, ge=0),
) -> list[ActivityResponse]:
    """List all activities, ordered newest first."""
    conn = request.app.state.conn.cursor()
    rows = conn.execute(
        """
        SELECT activity_id, activity_type, start_ts, end_ts, duration_seconds,
               distance_m, device_id, raw_fit_hash, ingested_at, schema_version, metadata
        FROM activities
        WHERE activity_type = ?
        ORDER BY start_ts DESC
        LIMIT ? OFFSET ?
        """,
        [activity_type, limit, offset],
    ).fetchall()
    return [_row_to_response(r) for r in rows]


@router.get("/{activity_id}/report", response_model=SessionReportResponse)
def get_session_report(activity_id: str, request: Request) -> SessionReportResponse:
    """
    Consolidated report endpoint — returns activity + key metrics + lengths + coaching
    in a single response for the printable session report page.
    """
    from datetime import datetime, timezone
    from garminlens.analytics import CoachingEngine

    conn = request.app.state.conn.cursor()

    row = conn.execute(
        """
        SELECT activity_id, activity_type, start_ts, end_ts, duration_seconds,
               distance_m, device_id, raw_fit_hash, ingested_at, schema_version, metadata
        FROM activities WHERE activity_id = ?
        """,
        [activity_id],
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Activity {activity_id!r} not found")

    activity = _row_to_response(row)

    # Metrics — all session-category computed metrics
    metric_rows = conn.execute(
        """
        SELECT metric_id, value, value_json, computed_at
        FROM computed_metrics WHERE activity_id = ?
        ORDER BY metric_id
        """,
        [activity_id],
    ).fetchall()
    config = request.app.state.config
    metrics: list[MetricValueResponse] = []
    for metric_id, value, value_json, computed_at in metric_rows:
        mc = config.metrics.get(metric_id)
        if mc is None or mc.category != "session":
            continue
        computed_at_dt = datetime.fromisoformat(str(computed_at)) if isinstance(computed_at, str) else computed_at
        metrics.append(MetricValueResponse(
            metric_id=metric_id,
            display_name=mc.display_name,
            value=float(value) if value is not None else None,
            value_json=value_json if isinstance(value_json, dict) else None,
            unit=mc.unit,
            category=mc.category,
            computed_at=computed_at_dt or datetime.now(timezone.utc),
        ))

    # Lengths
    act_cfg = config.activities.activities.get(activity.activity_type)
    lengths: list[LengthResponse] = []
    if act_cfg and act_cfg.length_table:
        length_rows = conn.execute(
            f"""
            SELECT length_id, activity_id, length_number, is_active, stroke_type,
                   distance_m, time_seconds, stroke_count, pace_seconds_per_100m,
                   swolf, dps_m, hr_avg_bpm, cadence
            FROM {act_cfg.length_table}
            WHERE activity_id = ?
            ORDER BY length_number
            """,
            [activity_id],
        ).fetchall()
        for lr in length_rows:
            lengths.append(LengthResponse(
                length_id=lr[0], activity_id=lr[1], length_number=lr[2],
                is_active=bool(lr[3]), stroke_type=lr[4],
                distance_m=lr[5], time_seconds=lr[6], stroke_count=lr[7],
                pace_seconds_per_100m=lr[8], swolf=lr[9], dps_m=lr[10],
                hr_avg_bpm=lr[11], cadence=lr[12],
            ))

    # Coaching — optional
    coaching: CoachingCritiqueResponse | None = None
    try:
        engine = CoachingEngine(conn, config)
        critique = engine.critique_activity(activity_id)
        def _lv(lv):
            return LeverResultResponse(
                lever_id=lv.lever_id, display_name=lv.display_name,
                triggered=lv.triggered, trigger_value=lv.trigger_value,
                threshold=lv.threshold, score=lv.score,
                prescription=lv.prescription, evidence_metric=lv.evidence_metric,
            )
        coaching = CoachingCritiqueResponse(
            activity_id=critique.activity_id,
            summary=critique.summary,
            primary_lever=_lv(critique.primary_lever) if critique.primary_lever else None,
            secondary_lever=_lv(critique.secondary_lever) if critique.secondary_lever else None,
            all_levers=[_lv(lv) for lv in critique.all_levers],
        )
    except Exception:
        pass

    return SessionReportResponse(
        activity=activity,
        metrics=metrics,
        lengths=lengths,
        coaching=coaching,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/{activity_id}", response_model=ActivityResponse)
def get_activity(activity_id: str, request: Request) -> ActivityResponse:
    """Get a single activity by ID."""
    conn = request.app.state.conn.cursor()
    row = conn.execute(
        """
        SELECT activity_id, activity_type, start_ts, end_ts, duration_seconds,
               distance_m, device_id, raw_fit_hash, ingested_at, schema_version, metadata
        FROM activities WHERE activity_id = ?
        """,
        [activity_id],
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Activity {activity_id!r} not found")
    return _row_to_response(row)
