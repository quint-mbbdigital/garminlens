"""garminlens summarize — print coaching critique for an activity"""
from __future__ import annotations
import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()


def summarize_command(
    activity_id: str = typer.Argument(..., help="Activity ID to summarize"),
) -> None:
    """Print coaching critique, key metrics, and set structure for one activity."""
    from pathlib import Path
    from garminlens.config import load_config
    from garminlens.db import get_connection
    from garminlens.analytics import CoachingEngine, TrendsComputer

    config = load_config()
    project_root = Path(__file__).parent.parent.parent.parent.parent.parent
    conn = get_connection(project_root / config.main.data_directory / "garminlens.db")

    row = conn.execute(
        "SELECT start_ts, distance_m, duration_seconds FROM activities WHERE activity_id = ?",
        [activity_id],
    ).fetchone()
    if row is None:
        console.print(f"[red]Activity not found:[/red] {activity_id}")
        raise typer.Exit(1)

    start_ts, dist_m, dur_s = row
    console.print(Panel(
        f"[bold]{str(start_ts)[:16]}[/bold]  |  "
        f"{dist_m:.0f}m  |  {(dur_s or 0)//60}min",
        title=f"Activity: {activity_id[:30]}",
    ))

    # Key metrics
    metrics_rows = conn.execute(
        "SELECT metric_id, value FROM computed_metrics WHERE activity_id = ? AND value IS NOT NULL",
        [activity_id],
    ).fetchall()
    key_ids = ["median_swolf", "median_pace_per_100m", "active_distance_m", "rest_creep_seconds", "consistency_score"]
    t = Table(title="Key Metrics")
    t.add_column("Metric"); t.add_column("Value", justify="right")
    for mid, val in metrics_rows:
        if str(mid) in key_ids:
            mc = config.metrics.get(str(mid))
            label = mc.display_name if mc else str(mid)
            if str(mid) == "median_pace_per_100m" and val:
                v_s = f"{int(val)//60}:{int(val)%60:02d}/100m"
            else:
                v_s = f"{val:.1f}"
            t.add_row(label, v_s)
    console.print(t)

    # Coaching critique
    engine   = CoachingEngine(conn, config)
    critique = engine.critique_activity(activity_id)
    console.print(Panel(critique.summary, title="Coaching", border_style="blue"))
    if critique.primary_lever:
        lv = critique.primary_lever
        console.print(f"[bold]Primary:[/bold] {lv.display_name} (score={lv.score:.2f})")
        console.print(f"[bold]Prescription:[/bold] {lv.prescription}")

    # Sets
    act_cfg = config.activities.activities.get("swim")
    if act_cfg:
        sets_rows = conn.execute(
            f"SELECT set_number, label, length_count, avg_pace, avg_swolf FROM {act_cfg.set_table} WHERE activity_id = ? ORDER BY set_number",
            [activity_id],
        ).fetchall()
        if sets_rows:
            st = Table(title="Sets")
            st.add_column("#"); st.add_column("Label"); st.add_column("Lengths", justify="right")
            st.add_column("Avg Pace"); st.add_column("SWOLF", justify="right")
            for sn, lbl, lc, ap, asw in sets_rows:
                pace_s = f"{int(ap)//60}:{int(ap)%60:02d}" if ap else "—"
                st.add_row(str(sn), str(lbl), str(lc), pace_s, f"{asw:.1f}" if asw else "—")
            console.print(st)
