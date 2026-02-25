"""GET /config/ui-tokens, /config/labels, /config/defaults, /config/metrics"""
from __future__ import annotations
from fastapi import APIRouter, Query, Request
from garminlens.api.schemas import UITokensResponse, UILabelsResponse, MetricCatalogEntryResponse

router = APIRouter(prefix="/config", tags=["config"])


@router.get("/ui-tokens", response_model=UITokensResponse)
def get_ui_tokens(request: Request) -> UITokensResponse:
    """
    Serve UI design tokens to the frontend.
    Frontend reads this once on startup to get stroke colors, set labels, theme,
    and the dashboard KPI metric definitions (replacing hardcoded KEY_METRICS).
    """
    config = request.app.state.config
    tokens = config.ui_tokens
    themes = config.ui_themes
    return UITokensResponse(
        stroke_tokens={k: v.model_dump() for k, v in tokens.stroke_tokens.items()},
        set_tokens={k: v.model_dump() for k, v in tokens.set_tokens.items()},
        rest_token=tokens.rest_token.model_dump(),
        themes={k: v.model_dump() for k, v in themes.themes.items()},
        active_theme=themes.active_theme,
        dashboard_metrics=[m.model_dump() for m in tokens.dashboard_metrics],
        activity_type_tokens={k: v.model_dump() for k, v in tokens.activity_type_tokens.items()},
    )


@router.get("/labels", response_model=UILabelsResponse)
def get_labels(request: Request) -> UILabelsResponse:
    """Serve all UI labels/strings to the frontend."""
    config = request.app.state.config
    labels = config.ui_labels
    return UILabelsResponse(locale=labels.locale, labels=labels.labels)


@router.get("/defaults")
def get_defaults(request: Request) -> dict:
    """
    Serve display and ingest defaults to the frontend.
    Includes default_activity_type so page components avoid hardcoding "swim".
    """
    cfg = request.app.state.config
    d = cfg.defaults.ui
    thresholds = d.score_display_thresholds
    return {
        "default_theme": d.default_theme,
        "default_unit_system": d.default_unit_system,
        "default_time_window_days": d.default_time_window_days,
        "default_activity_type": cfg.defaults.ingest.default_activity_type,
        "score_display_thresholds": {
            "good": thresholds.good,
            "ok": thresholds.ok,
        },
    }


@router.get("/metrics", response_model=list[MetricCatalogEntryResponse])
def get_metric_catalog(
    request: Request,
    activity_type: str = Query("swim"),
) -> list[MetricCatalogEntryResponse]:
    """
    Serve metric catalog from config.

    Returns all metrics defined in config/metrics/*.yaml, optionally filtered by
    activity_type. Pure config read — no DB query.
    """
    cfg = request.app.state.config
    # Determine which activity types share metrics: for now, return all metrics
    # whose category is any of "length", "set", "session" if activity_type matches.
    # Since metrics are global (not per-activity in config), return all for any type.
    # Frontend uses this for metric discovery, not activity filtering.
    _ = activity_type  # validated but used for future multi-sport filtering

    return [
        MetricCatalogEntryResponse(
            metric_id=metric_id,
            display_name=mc.display_name,
            unit=mc.unit,
            category=mc.category,
            trendable=mc.trendable,
            higher_is_better=mc.higher_is_better,
            format_type=mc.ui.format,
        )
        for metric_id, mc in cfg.metrics.items()
    ]
