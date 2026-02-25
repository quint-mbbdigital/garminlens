"""garminlens export — export an activity to CSV or Markdown"""
from __future__ import annotations
from enum import Enum
from pathlib import Path
import typer
from rich.console import Console

console = Console()


class ExportFormat(str, Enum):
    csv = "csv"
    markdown = "md"


def export_command(
    activity_id: str = typer.Argument(..., help="Activity ID to export"),
    fmt: ExportFormat = typer.Option(ExportFormat.csv, "--format", "-f"),
    output: Path = typer.Option(None, "--output", "-o", help="Output file path"),
) -> None:
    """Export an activity's lengths and metrics to CSV or Markdown."""
    from garminlens.config import load_config
    from garminlens.db import get_connection

    config = load_config()
    project_root = Path(__file__).parent.parent.parent.parent.parent.parent
    conn = get_connection(project_root / config.main.data_directory / "garminlens.db")

    row = conn.execute("SELECT start_ts, distance_m FROM activities WHERE activity_id = ?", [activity_id]).fetchone()
    if row is None:
        console.print(f"[red]Activity not found:[/red] {activity_id}")
        raise typer.Exit(1)

    act_cfg = config.activities.activities.get("swim")
    length_rows = conn.execute(
        f"SELECT length_number, is_active, stroke_type, distance_m, time_seconds, stroke_count, pace_seconds_per_100m, swolf, dps_m FROM {act_cfg.length_table} WHERE activity_id = ? ORDER BY length_number",
        [activity_id],
    ).fetchall() if act_cfg else []

    if fmt == ExportFormat.csv:
        lines = ["length_number,is_active,stroke_type,distance_m,time_seconds,stroke_count,pace_s_per_100m,swolf,dps_m"]
        for r in length_rows:
            lines.append(",".join("" if v is None else str(v) for v in r))
        content = "\n".join(lines)
        default_name = f"{activity_id}.csv"
    else:
        start = str(row[0])[:10]
        dist  = row[1]
        lines = [f"# Swim — {start} ({dist:.0f}m)\n"]
        lines.append("| # | Active | Stroke | Time (s) | Pace | SWOLF |")
        lines.append("|---|--------|--------|----------|------|-------|")
        for r in length_rows:
            n, active, stroke, _, time_s, _, pace, swolf, _ = r
            pace_s = f"{int(pace)//60}:{int(pace)%60:02d}" if pace else "—"
            swolf_s = f"{swolf:.1f}" if swolf else "—"
            lines.append(f"| {n} | {'Yes' if active else '—'} | {stroke or '—'} | {time_s:.1f} | {pace_s} | {swolf_s} |")
        content = "\n".join(lines)
        default_name = f"{activity_id}.md"

    out_path = output or Path(default_name)
    out_path.write_text(content, encoding="utf-8")
    console.print(f"[green]Exported[/green] {len(length_rows)} lengths -> {out_path}")
