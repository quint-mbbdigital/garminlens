"""garminlens diff — compare two activities"""
from __future__ import annotations
import typer
from rich.console import Console
from rich.table import Table

console = Console()


def diff_command(
    id1: str = typer.Argument(..., help="First activity ID"),
    id2: str = typer.Argument(..., help="Second activity ID"),
) -> None:
    """Compare key metrics between two swim activities side-by-side."""
    from pathlib import Path
    from garminlens.config import load_config
    from garminlens.db import get_connection

    config = load_config()
    project_root = Path(__file__).parent.parent.parent.parent.parent.parent
    conn = get_connection(project_root / config.main.data_directory / "garminlens.db")

    def load_metrics(aid: str) -> dict:
        rows = conn.execute(
            "SELECT metric_id, value FROM computed_metrics WHERE activity_id = ? AND value IS NOT NULL",
            [aid],
        ).fetchall()
        return {str(r[0]): float(r[1]) for r in rows}

    def load_header(aid: str) -> str:
        row = conn.execute(
            "SELECT start_ts, distance_m FROM activities WHERE activity_id = ?", [aid]
        ).fetchone()
        if row is None:
            return aid
        return f"{str(row[0])[:10]} ({row[1]:.0f}m)"

    for aid in (id1, id2):
        if conn.execute("SELECT 1 FROM activities WHERE activity_id = ?", [aid]).fetchone() is None:
            console.print(f"[red]Not found:[/red] {aid}")
            raise typer.Exit(1)

    m1 = load_metrics(id1)
    m2 = load_metrics(id2)
    h1 = load_header(id1)
    h2 = load_header(id2)

    key_metrics = ["median_swolf", "median_pace_per_100m", "active_distance_m",
                   "total_rest_seconds", "rest_creep_seconds", "consistency_score"]

    t = Table(title="Activity Comparison")
    t.add_column("Metric")
    t.add_column(h1, justify="right")
    t.add_column(h2, justify="right")
    t.add_column("Delta", justify="right")

    for mid in key_metrics:
        mc = config.metrics.get(mid)
        label = mc.display_name if mc else mid
        v1 = m1.get(mid)
        v2 = m2.get(mid)
        if v1 is None and v2 is None:
            continue

        def fmt(v, metric_id):
            if v is None: return "—"
            if metric_id == "median_pace_per_100m":
                return f"{int(v)//60}:{int(v)%60:02d}"
            return f"{v:.1f}"

        delta = ""
        if v1 is not None and v2 is not None:
            d = v2 - v1
            higher = (mc.higher_is_better if mc else None)
            improved = (d > 0 and higher) or (d < 0 and higher is False)
            color = "green" if improved else "red"
            delta = f"[{color}]{d:+.1f}[/{color}]"

        t.add_row(label, fmt(v1, mid), fmt(v2, mid), delta)

    console.print(t)
