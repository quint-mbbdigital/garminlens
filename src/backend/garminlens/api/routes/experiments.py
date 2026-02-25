"""GET /experiments, GET /experiments/{id}/weeks, POST /experiments/from-template"""
from __future__ import annotations
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel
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


class CreateFromTemplateRequest(BaseModel):
    template_id: str
    start_date: str | None = None    # ISO date "YYYY-MM-DD"
    custom_id: str | None = None


@router.post("/from-template", response_model=ExperimentSummaryResponse)
def create_from_template(
    body: CreateFromTemplateRequest,
    request: Request,
) -> ExperimentSummaryResponse:
    """Instantiate a new experiment YAML from an existing template."""
    from datetime import date as dateclass
    engine = ExperimentEngine(request.app.state.conn.cursor(), request.app.state.config)
    start = dateclass.fromisoformat(body.start_date) if body.start_date else None
    try:
        engine.create_from_template(body.template_id, start_date=start, custom_id=body.custom_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    # Reload and return the new experiment
    experiments = engine.load_experiments()
    new_id = body.custom_id or f"{body.template_id}_{(start or dateclass.today()).strftime('%Y%m%d')}"
    created = next((e for e in experiments if e.id == new_id), None)
    if created is None:
        raise HTTPException(status_code=500, detail="Experiment created but not found after reload")
    return ExperimentSummaryResponse(
        id=created.id,
        display_name=created.display_name,
        description=created.description,
        activity_type=created.activity_type,
    )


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
