"""
FastAPI application factory for GarminLens.

Creates and configures the FastAPI app with all routers, CORS, and startup
lifecycle that connects to DuckDB and runs pending migrations.

Local-only design: CORS origins come from config/main.yaml.
See docs/EXTENDING_INTEGRATIONS.md §local-fastapi.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from garminlens.config.models import ConfigModel
from garminlens.db import apply_pending_migrations, get_connection


def create_app(config: ConfigModel, project_root: Path | None = None) -> FastAPI:
    """
    Build and configure the GarminLens FastAPI application.

    Args:
        config: Loaded ConfigModel from load_config().
        project_root: Root of the project for resolving data/migration paths.
                      Defaults to parent of config/ directory.

    Returns:
        Configured FastAPI application instance, ready to serve.
    """
    if project_root is None:
        project_root = Path(__file__).parent.parent.parent.parent.parent

    app = FastAPI(
        title="GarminLens",
        description="Local-first Garmin fitness analytics API",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # CORS — localhost only; origins from config/main.yaml
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.main.api_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Stash resolved paths for startup
    app.state.project_root = project_root
    app.state.config = config

    @app.on_event("startup")
    def startup() -> None:
        db_path = project_root / config.main.data_directory / "garminlens.db"
        migrations_dir = project_root / config.main.migrations_directory
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = get_connection(db_path)
        applied = apply_pending_migrations(conn, migrations_dir)
        app.state.conn = conn
        logger.info(
            f"GarminLens API started — db={db_path}, "
            f"migrations_applied={applied}"
        )

    @app.on_event("shutdown")
    def shutdown() -> None:
        from garminlens.db.connection import close_connection
        close_connection()
        logger.info("GarminLens API stopped")

    # Register all route modules
    from garminlens.api.routes import (
        activities,
        analytics,
        coaching,
        config as config_routes,
        experiments,
        ingest,
        lengths,
        metrics,
        sets,
    )
    app.include_router(activities.router)
    app.include_router(lengths.router)
    app.include_router(sets.router)
    app.include_router(metrics.router)
    app.include_router(ingest.router)
    app.include_router(analytics.router)
    app.include_router(coaching.router)
    app.include_router(experiments.router)
    app.include_router(config_routes.router)

    @app.get("/health", tags=["meta"])
    def health() -> dict:
        return {"status": "ok", "version": "0.1.0"}

    return app
