"""GET /experiments and GET /experiments/{id}/weeks"""
from __future__ import annotations
from fastapi import APIRouter, Query, Request
from garminlens.api.schemas import ExperimentSummaryResponse, ExperimentWeekRowResponse
from garminlens.analytics import ExperimentEngine

router = APIRouter(prefix="/experiments", tags=["experiments"])


@router.get("", response_model=list[ExperimentSummaryResponse])
def list_experiments(request: Request) -> list[ExperimentSummaryResponse]:
    """List all available experiment templates."""
    engine = ExperimentEngine(request.app.state.conn.cursor(), request.app.state.config)
    return [
        ExperimentSummaryResponse(
            id=e.id,
            display_name=e.display_name,
            description=e.description,
            activity_type=e.activity_type,
        )
        for e in engine.load_experiments()
    ]


@router.get("/{experiment_id}/weeks", response_model=list[ExperimentWeekRowResponse])
def get_experiment_weeks(
    experiment_id: str,
    request: Request,
    activity_type: str = Query("swim"),
) -> list[ExperimentWeekRowResponse]:
    """Return scored weekly rows for an experiment template."""
    engine = ExperimentEngine(request.app.state.conn.cursor(), request.app.state.config)
    rows   = engine.get_weekly_rows(experiment_id, activity_type)
    return [
        ExperimentWeekRowResponse(
            week_number=r.week_number,
            week_start=r.week_start,
            week_end=r.week_end,
            sessions=r.sessions,
            metrics=r.metrics,
            score=r.score,
            targets_met=r.targets_met,
            is_current_week=r.is_current_week,
        )
        for r in rows
    ]
