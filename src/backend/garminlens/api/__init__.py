"""
FastAPI application package for GarminLens.

Public API:
    create_app(config) -> FastAPI

The API is local-only (127.0.0.1) by design.
See docs/EXTENDING_INTEGRATIONS.md §local-fastapi.
"""

from garminlens.api.app import create_app

__all__ = ["create_app"]
