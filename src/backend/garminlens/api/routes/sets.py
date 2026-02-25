"""GET /activities/{activity_id}/sets"""
from __future__ import annotations
import json
from fastapi import APIRouter, HTTPException, Request
from garminlens.api.schemas import SetResponse

router = APIRouter(prefix="/activities", tags=["sets"])


@router.get("/{activity_id}/sets", response_model=list[SetResponse])
def get_sets(activity_id: str, request: Request) -> list[SetResponse]:
    """Return reconstructed sets for an activity."""
    conn   = request.app.state.conn.cursor()
    config = request.app.state.config

    row = conn.execute("SELECT activity_type FROM activities WHERE activity_id = ?", [activity_id]).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Activity {activity_id!r} not found")

    activity_type = str(row[0])
    act_cfg = config.activities.activities.get(activity_type)
    if act_cfg is None:
        return []

    result = conn.execute(
        f"SELECT * FROM {act_cfg.set_table} WHERE activity_id = ? ORDER BY set_number",
        [activity_id],
    )
    columns = [d[0] for d in result.description]
    rows = result.fetchall()
    out = []
    for r in rows:
        d = dict(zip(columns, r))
        v = d.get("stroke_mix")
        if isinstance(v, str):
            try:
                d["stroke_mix"] = json.loads(v)
            except Exception:
                d["stroke_mix"] = {}
        out.append(SetResponse(**{k: v for k, v in d.items() if k in SetResponse.model_fields}))
    return out
