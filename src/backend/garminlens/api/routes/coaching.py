"""GET /coaching/{activity_id} and GET /coaching/notifications"""
from __future__ import annotations
from fastapi import APIRouter, HTTPException, Query, Request
from garminlens.api.schemas import CoachingCritiqueResponse, LeverResultResponse, NotificationResponse
from garminlens.analytics import CoachingEngine, NotificationEngine

router = APIRouter(prefix="/coaching", tags=["coaching"])


def _lever_to_response(lv) -> LeverResultResponse:
    return LeverResultResponse(
        lever_id=lv.lever_id,
        display_name=lv.display_name,
        triggered=lv.triggered,
        trigger_value=lv.trigger_value,
        threshold=lv.threshold,
        score=lv.score,
        prescription=lv.prescription,
        evidence_metric=lv.evidence_metric,
    )


@router.get("/{activity_id}", response_model=CoachingCritiqueResponse)
def get_coaching(activity_id: str, request: Request) -> CoachingCritiqueResponse:
    """Return coaching critique and lever prescriptions for one activity."""
    conn   = request.app.state.conn.cursor()
    config = request.app.state.config

    if conn.execute("SELECT 1 FROM activities WHERE activity_id = ?", [activity_id]).fetchone() is None:
        raise HTTPException(status_code=404, detail=f"Activity {activity_id!r} not found")

    engine   = CoachingEngine(conn, config)
    critique = engine.critique_activity(activity_id)

    return CoachingCritiqueResponse(
        activity_id=critique.activity_id,
        summary=critique.summary,
        primary_lever=_lever_to_response(critique.primary_lever) if critique.primary_lever else None,
        secondary_lever=_lever_to_response(critique.secondary_lever) if critique.secondary_lever else None,
        all_levers=[_lever_to_response(lv) for lv in critique.all_levers],
    )


@router.get("/notifications/all", response_model=list[NotificationResponse])
def get_notifications(
    request: Request,
    activity_type: str = Query("swim"),
) -> list[NotificationResponse]:
    """Check all notification triggers and return any that fire."""
    engine = NotificationEngine(request.app.state.conn.cursor(), request.app.state.config)
    notifs = engine.check_all(activity_type)
    return [
        NotificationResponse(
            notification_type=n.notification_type,
            message=n.message,
            activity_id=n.activity_id,
            severity=n.severity,
        )
        for n in notifs
    ]
