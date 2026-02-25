"""GET /activities/{activity_id}/lengths"""
from __future__ import annotations
import json
from fastapi import APIRouter, HTTPException, Query, Request
from garminlens.api.schemas import LengthResponse

router = APIRouter(prefix="/activities", tags=["lengths"])


@router.get("/{activity_id}/lengths", response_model=list[LengthResponse])
def get_lengths(
    activity_id: str,
    request: Request,
    active_only: bool = Query(False),
) -> list[LengthResponse]:
    """Return all per-length records for an activity."""
    conn   = request.app.state.conn.cursor()
    config = request.app.state.config

    row = conn.execute("SELECT activity_type FROM activities WHERE activity_id = ?", [activity_id]).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Activity {activity_id!r} not found")

    activity_type = str(row[0])
    act_cfg = config.activities.activities.get(activity_type)
    if act_cfg is None or not act_cfg.supports_lengths:
        return []

    table = act_cfg.length_table
    where = "WHERE activity_id = ?" + (" AND is_active = TRUE" if active_only else "")
    result = conn.execute(
        f"SELECT * FROM {table} {where} ORDER BY length_number",
        [activity_id],
    )
    columns = [d[0] for d in result.description]
    rows = result.fetchall()
    out = []
    for r in rows:
        d = dict(zip(columns, r))
        for json_col in ("raw_fields", "provenance"):
            v = d.get(json_col)
            if isinstance(v, str):
                try:
                    d[json_col] = json.loads(v)
                except Exception:
                    d[json_col] = None
        out.append(LengthResponse(**{k: v for k, v in d.items() if k in LengthResponse.model_fields}))
    return out
