"""garminlens watch — start an auto-ingest watcher (folder or email)"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

console = Console()


def watch_command(
    folder: Optional[Path] = typer.Option(
        None,
        "--folder",
        "-f",
        help="Directory to watch for .fit/.zip files (overrides config/main.yaml watched_folder_path).",
    ),
    email: bool = typer.Option(
        False,
        "--email",
        "-e",
        help="Start the IMAP email polling watcher (configured in config/ingest.yaml).",
    ),
    both: bool = typer.Option(
        False,
        "--both",
        "-b",
        help="Start both folder watcher and email poller concurrently.",
    ),
) -> None:
    """
    Start auto-ingest watcher(s).

    \b
    Examples:
        garminlens watch --folder ~/Downloads    # watch a folder
        garminlens watch --email                 # poll IMAP inbox
        garminlens watch --both                  # both at once
        garminlens watch                         # uses watched_folder_path from config
    """
    from garminlens.config import load_config
    from garminlens.db import apply_pending_migrations, get_connection
    from garminlens.ingest import IngestPipeline
    from garminlens.ingest.email_watcher import EmailWatcher
    from garminlens.ingest.watcher import FolderWatcher
    from garminlens.utils.logging import configure_logging

    config = load_config()
    configure_logging(config.main.log_level, config.main.log_format == "json")
    project_root = Path(__file__).parent.parent.parent.parent.parent.parent

    db_path = project_root / config.main.data_directory / "garminlens.db"
    conn = get_connection(db_path)
    apply_pending_migrations(conn, project_root / config.main.migrations_directory)

    pipeline = IngestPipeline.create(conn, config, project_root)

    # Resolve which watchers to start
    start_folder = folder is not None or both
    start_email = email or both

    # If no explicit flags, fall back to folder watcher using config path
    if not start_folder and not start_email:
        if config.main.watched_folder_path:
            folder = Path(config.main.watched_folder_path).expanduser()
            start_folder = True
        else:
            console.print(
                "[yellow]No watcher mode selected.[/yellow] "
                "Use --folder, --email, or --both. "
                "You can also set watched_folder_path in config/main.yaml."
            )
            raise typer.Exit(1)

    active_watchers: list[str] = []

    # ── Folder watcher ────────────────────────────────────────────────────────
    folder_watcher: FolderWatcher | None = None
    if start_folder:
        watch_dir = folder or (
            Path(config.main.watched_folder_path).expanduser()
            if config.main.watched_folder_path
            else None
        )
        if watch_dir is None:
            console.print(
                "[red]Error:[/red] --folder required when using --both without a "
                "watched_folder_path set in config/main.yaml."
            )
            raise typer.Exit(1)

        folder_watcher = FolderWatcher(pipeline, watch_dir)
        folder_watcher.start()
        active_watchers.append(f"Folder watcher → {watch_dir}")

    # ── Email watcher ─────────────────────────────────────────────────────────
    email_thread = None
    if start_email:
        email_cfg = config.ingest_config.email
        if not email_cfg.enabled:
            console.print(
                "[yellow]Warning:[/yellow] Email ingest is disabled in config/ingest.yaml "
                "(enabled: false). Set enabled: true and configure IMAP credentials."
            )
            if not start_folder:
                raise typer.Exit(1)
        else:
            import threading

            watcher = EmailWatcher(email_cfg, pipeline)

            def _email_loop() -> None:
                try:
                    watcher.watch()
                except KeyboardInterrupt:
                    pass

            email_thread = threading.Thread(
                target=_email_loop,
                daemon=True,
                name="garminlens-email-watcher",
            )
            email_thread.start()
            active_watchers.append(
                f"Email watcher → {email_cfg.imap_host}:{email_cfg.imap_port} "
                f"({email_cfg.folder}, every {email_cfg.poll_interval_seconds}s)"
            )

    if not active_watchers:
        console.print("[red]No watchers started.[/red]")
        raise typer.Exit(1)

    console.print("[green]GarminLens auto-ingest running[/green]")
    for desc in active_watchers:
        console.print(f"  • {desc}")
    console.print("Press [bold]Ctrl+C[/bold] to stop.\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        console.print("\n[yellow]Stopping watchers...[/yellow]")
        if folder_watcher:
            folder_watcher.stop()
        # email_thread is daemon — exits automatically when main thread ends
        console.print("[green]Stopped.[/green]")
