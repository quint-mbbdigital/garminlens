"""GET /activities and GET /activities/{activity_id}"""
from __future__ import annotations
import json
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Query, Request
from garminlens.api.schemas import ActivityResponse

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
