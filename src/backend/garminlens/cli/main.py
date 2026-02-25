"""
GarminLens CLI — Typer application root.

Entry point defined in pyproject.toml:
    [project.scripts]
    garminlens = "garminlens.cli.main:app"

See docs/EXTENDING_INTEGRATIONS.md §rich-cli.
"""
from __future__ import annotations
import typer
from garminlens.cli.commands.diff import diff_command
from garminlens.cli.commands.experiment import experiment_command
from garminlens.cli.commands.export import export_command
from garminlens.cli.commands.ingest import ingest_command
from garminlens.cli.commands.recompute import recompute_command
from garminlens.cli.commands.summarize import summarize_command
from garminlens.cli.commands.validate import validate_command
from garminlens.cli.commands.watch import watch_command

app = typer.Typer(
    name="garminlens",
    help="GarminLens — local-first Garmin swim analytics.",
    add_completion=False,
)

app.command("ingest")(ingest_command)
app.command("validate")(validate_command)
app.command("summarize")(summarize_command)
app.command("diff")(diff_command)
app.command("export")(export_command)
app.command("recompute")(recompute_command)
app.command("experiment")(experiment_command)
app.command("watch")(watch_command)


@app.command("serve")
def serve(
    host: str = typer.Option("127.0.0.1", "--host"),
    port: int = typer.Option(8000, "--port"),
    reload: bool = typer.Option(False, "--reload", help="Auto-reload on file changes (dev)"),
) -> None:
    """Start the GarminLens FastAPI server."""
    import uvicorn
    from garminlens.config import load_config
    from garminlens.api import create_app
    from pathlib import Path

    config = load_config()
    project_root = Path(__file__).parent.parent.parent.parent.parent
    app_instance = create_app(config, project_root)

    uvicorn.run(
        app_instance,
        host=host,
        port=port,
        reload=reload,
        log_level=config.main.log_level.lower(),
    )

if __name__ == "__main__":
    app()