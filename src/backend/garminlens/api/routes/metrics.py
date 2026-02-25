"""GET /activities/{activity_id}/metrics"""
from __future__ import annotations
import json
from datetime import datetime
from fastapi import APIRouter, HTTPException, Request
from garminlens.api.schemas import MetricValueResponse

router = APIRouter(prefix="/activities", tags=["metrics"])


@router.get("/{activity_id}/metrics", response_model=list[MetricValueResponse])
def get_metrics(activity_id: str, request: Request) -> list[MetricValueResponse]:
    """Return all computed metrics for an activity."""
    conn   = request.app.state.conn.cursor()
    config = request.app.state.config

    if conn.execute("SELECT 1 FROM activities WHERE activity_id = ?", [activity_id]).fetchone() is None:
        raise HTTPException(status_code=404, detail=f"Activity {activity_id!r} not found")

    result = conn.execute(
        "SELECT metric_id, value, value_json, category, computed_at, provenance FROM computed_metrics WHERE activity_id = ?",
        [activity_id],
    )
    rows = result.fetchall()
    out = []
    for mid, val, val_json, cat, computed_at, prov in rows:
        mc = config.metrics.get(str(mid))
        if mc is None:
            continue
        vj = None
        if val_json:
            try:
                vj = json.loads(str(val_json)) if isinstance(val_json, str) else val_json
            except Exception:
                pass
        prov_d = {}
        if prov:
            try:
                prov_d = json.loads(str(prov)) if isinstance(prov, str) else prov
            except Exception:
                pass
        ca = computed_at
        if isinstance(ca, str):
            ca = datetime.fromisoformat(ca)
        out.append(MetricValueResponse(
            metric_id=str(mid),
            display_name=mc.display_name,
            value=float(val) if val is not None else None,
            value_json=vj,
            unit=mc.unit,
            category=str(cat),
            computed_at=ca,
            provenance=prov_d,
        ))
    return out
