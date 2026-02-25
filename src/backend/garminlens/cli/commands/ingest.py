"""garminlens ingest — ingest a .fit or .zip file"""
from __future__ import annotations
from pathlib import Path
import typer
from rich.console import Console
from rich.table import Table

console = Console()


def ingest_command(
    path: Path = typer.Argument(..., help=".fit or .zip file to ingest"),
    watch: bool = typer.Option(False, "--watch", "-w", help="Watch a directory and auto-ingest"),
) -> None:
    """Ingest a Garmin .fit file or export .zip into the database."""
    from garminlens.config import load_config
    from garminlens.db import get_connection, apply_pending_migrations
    from garminlens.ingest import IngestPipeline, FolderWatcher
    from garminlens.metrics import MetricEngine
    from garminlens.reconstruct import ReconstructionEngine
    from garminlens.utils.logging import configure_logging

    config = load_config()
    configure_logging(config.main.log_level, config.main.log_format == "json")
    project_root = Path(__file__).parent.parent.parent.parent.parent.parent

    db_path = project_root / config.main.data_directory / "garminlens.db"
    conn = get_connection(db_path)
    apply_pending_migrations(conn, project_root / config.main.migrations_directory)

    pipeline      = IngestPipeline.create(conn, config, project_root)
    metric_engine = MetricEngine(conn, config)
    recon_engine  = ReconstructionEngine(conn, config)

    if watch:
        console.print(f"[blue]Watching[/blue] {path} for .fit and .zip files...")
        watcher = FolderWatcher(pipeline, path)
        watcher.start()
        try:
            import time
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            watcher.stop()
            console.print("[yellow]Watcher stopped[/yellow]")
        return

    if not path.exists():
        console.print(f"[red]Error:[/red] File not found: {path}")
        raise typer.Exit(1)

    console.print(f"Ingesting [bold]{path.name}[/bold]...")
    results = pipeline.ingest(path)

    table = Table(title="Ingest Results")
    table.add_column("File")
    table.add_column("Status")
    table.add_column("Activity ID")
    table.add_column("Flags")
    table.add_column("Time")

    for r in results:
        status_color = {"ingested": "green", "duplicate": "yellow", "quarantined": "red"}.get(r.status.value, "white")
        if r.status.value == "ingested" and r.activity_id:
            try:
                metrics = metric_engine.compute_for_activity(r.activity_id)
                sets    = recon_engine.reconstruct_for_activity(r.activity_id)
                console.print(f"  [dim]-> {len(metrics)} metrics, {len(sets)} sets[/dim]")
            except Exception as e:
                console.print(f"  [red]Engine error:[/red] {e}")
        table.add_row(
            Path(r.source_path).name,
            f"[{status_color}]{r.status.value}[/{status_color}]",
            r.activity_id or "—",
            ", ".join(r.quality_flags) or "none",
            f"{r.elapsed_seconds:.2f}s",
        )

    console.print(table)
