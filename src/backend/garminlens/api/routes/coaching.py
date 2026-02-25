"""GET /coaching/{activity_id}, GET /coaching/{id}/workout, GET /coaching/notifications"""
from __future__ import annotations
from fastapi import APIRouter, HTTPException, Query, Request
from garminlens.api.schemas import (
    CoachingCritiqueResponse, LeverResultResponse, NotificationResponse,
    WorkoutPlanResponse, WorkoutSetResponse,
)
from garminlens.analytics import CoachingEngine, NotificationEngine
from garminlens.analytics.workout_gen import WorkoutGenerator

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


@router.get("/{activity_id}/workout", response_model=WorkoutPlanResponse)
def get_workout(activity_id: str, request: Request) -> WorkoutPlanResponse:
    """Generate a structured next-session workout plan from the session's coaching critique."""
    conn   = request.app.state.conn.cursor()
    config = request.app.state.config

    if conn.execute("SELECT 1 FROM activities WHERE activity_id = ?", [activity_id]).fetchone() is None:
        raise HTTPException(status_code=404, detail=f"Activity {activity_id!r} not found")

    engine   = CoachingEngine(conn, config)
    critique = engine.critique_activity(activity_id)

    # Derive primary stroke from session's stroke_mix metric (stored as JSON in computed_metrics)
    stroke_row = conn.execute(
        "SELECT value_json FROM computed_metrics WHERE activity_id = ? AND metric_id = 'stroke_mix_pct'",
        [activity_id],
    ).fetchone()
    primary_stroke: str | None = None
    if stroke_row and stroke_row[0]:
        import json
        mix: dict = json.loads(stroke_row[0]) if isinstance(stroke_row[0], str) else stroke_row[0]
        if mix:
            primary_stroke = max(mix, key=lambda k: mix[k])

    generator = WorkoutGenerator(config)
    plan = generator.generate(critique, primary_stroke=primary_stroke)

    return WorkoutPlanResponse(
        activity_id=plan.activity_id,
        focus=plan.focus,
        sets=[
            WorkoutSetResponse(
                reps=s.reps,
                distance_m=s.distance_m,
                rest_seconds=s.rest_seconds,
                intensity=s.intensity,
                stroke=s.stroke,
                target_hint=s.target_hint,
            )
            for s in plan.sets
        ],
        rationale=plan.rationale,
        primary_stroke=plan.primary_stroke,
        total_distance_m=plan.total_distance_m,
        estimated_duration_minutes=plan.estimated_duration_minutes,
        markdown=plan.as_markdown(),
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
