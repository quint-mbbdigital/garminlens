"""garminlens experiment — manage experiment templates and create new instances"""
from __future__ import annotations

from pathlib import Path
from datetime import date as dateclass

import typer
from rich.console import Console
from rich.table import Table

console = Console()


def experiment_command(
    list_templates: bool = typer.Option(False, "--list", "-l", help="List available templates"),
    template: str | None = typer.Option(None, "--template", "-t", help="Template ID to instantiate"),
    start: str | None = typer.Option(None, "--start", "-s", help="Start date (YYYY-MM-DD)"),
    custom_id: str | None = typer.Option(None, "--id", help="Custom ID for the new experiment"),
) -> None:
    """
    List experiment templates or create a new experiment instance from a template.

    Examples:
      garminlens experiment --list
      garminlens experiment --template swim_8_week_aerobic_base --start 2026-03-01
      garminlens experiment --template swim_deload_week
    """
    from garminlens.config import load_config
    from garminlens.db import get_connection
    from garminlens.analytics import ExperimentEngine

    config = load_config()
    project_root = Path(__file__).parent.parent.parent.parent.parent.parent
    conn = get_connection(project_root / config.main.data_directory / "garminlens.db")
    engine = ExperimentEngine(conn.cursor(), config)

    if list_templates or template is None:
        experiments = engine.load_experiments()
        if not experiments:
            console.print("[yellow]No experiment templates found.[/yellow]")
            return

        table = Table(title="Available Experiment Templates", show_header=True)
        table.add_column("ID", style="cyan", no_wrap=True)
        table.add_column("Name", style="white")
        table.add_column("Activity", style="dim")
        table.add_column("Weeks", justify="right", style="dim")
        table.add_column("Description", style="dim")

        for exp in experiments:
            table.add_row(
                exp.id,
                exp.display_name,
                exp.activity_type,
                str(exp.weeks_to_show),
                exp.description[:60] + ("…" if len(exp.description) > 60 else ""),
            )
        console.print(table)
        return

    # Instantiate a template
    start_date: dateclass | None = None
    if start:
        try:
            start_date = dateclass.fromisoformat(start)
        except ValueError:
            console.print(f"[red]Invalid date format: {start!r}. Use YYYY-MM-DD.[/red]")
            raise typer.Exit(1)

    try:
        out_path = engine.create_from_template(template, start_date=start_date, custom_id=custom_id)
        console.print(f"[green]✓[/green] Created experiment: [cyan]{out_path.name}[/cyan]")
        console.print(f"  Restart the API server to make it available via GET /experiments.")
    except ValueError as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)
