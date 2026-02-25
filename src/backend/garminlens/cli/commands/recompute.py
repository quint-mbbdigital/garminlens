"""garminlens recompute — re-run metrics + reconstruction from stored lengths"""
from __future__ import annotations
from pathlib import Path
import typer
from rich.console import Console
from rich.progress import track

console = Console()


def recompute_command(
    activity_id: str = typer.Argument(None, help="Activity ID (omit for --all)"),
    all_activities: bool = typer.Option(False, "--all", help="Recompute every activity"),
) -> None:
    """Re-run MetricEngine and ReconstructionEngine without re-ingesting."""
    from garminlens.config import load_config
    from garminlens.db import get_connection
    from garminlens.metrics import MetricEngine
    from garminlens.reconstruct import ReconstructionEngine
    from garminlens.ingest.hooks import PostIngestHooks

    config = load_config()
    project_root = Path(__file__).parent.parent.parent.parent.parent.parent
    conn = get_connection(project_root / config.main.data_directory / "garminlens.db")

    metric_engine = MetricEngine(conn, config)
    recon_engine  = ReconstructionEngine(conn, config)
    hooks         = PostIngestHooks(conn, config)

    if all_activities:
        rows = conn.execute("SELECT activity_id, activity_type FROM activities ORDER BY start_ts").fetchall()
        ids  = [(str(r[0]), str(r[1])) for r in rows]
        console.print(f"Recomputing {len(ids)} activities...")
        for aid, atype in track(ids, description="Recomputing"):
            hooks.invalidate_cache(aid, atype)
            metric_engine.compute_for_activity(aid)
            recon_engine.reconstruct_for_activity(aid)
        console.print(f"[green]Done.[/green] Recomputed {len(ids)} activities.")
    elif activity_id:
        row = conn.execute("SELECT activity_type FROM activities WHERE activity_id = ?", [activity_id]).fetchone()
        if row is None:
            console.print(f"[red]Not found:[/red] {activity_id}")
            raise typer.Exit(1)
        hooks.invalidate_cache(activity_id, str(row[0]))
        metrics = metric_engine.compute_for_activity(activity_id)
        sets    = recon_engine.reconstruct_for_activity(activity_id)
        console.print(f"[green]Done.[/green] Recomputed {len(metrics)} metrics, {len(sets)} sets for {activity_id}")
    else:
        console.print("[red]Provide an activity_id or --all[/red]")
        raise typer.Exit(1)
