"""
GarminLens application entry point.

Can be run as:
  python -m garminlens.main          # starts FastAPI server
  python -m garminlens.cli.main      # starts Typer CLI

See docs/EXTENDING_INTEGRATIONS.md.
"""
from __future__ import annotations

import sys
from pathlib import Path


def main() -> None:
    """Start the FastAPI server (default entry point)."""
    from garminlens.config import load_config
    from garminlens.api import create_app
    import uvicorn

    config = load_config()
    project_root = Path(__file__).parent.parent.parent.parent

    app = create_app(config, project_root)
    uvicorn.run(
        app,
        host=config.main.api_host,
        port=config.main.api_port,
        log_level=config.main.log_level.lower(),
    )


if __name__ == "__main__":
    main()
