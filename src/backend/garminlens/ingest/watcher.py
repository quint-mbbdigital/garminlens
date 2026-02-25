"""
Filesystem watcher for GarminLens auto-ingest.

Monitors a directory (e.g. ~/Downloads) for newly created or moved .fit/.zip files
and automatically ingests them via IngestPipeline.

Uses the watchdog library for cross-platform filesystem event handling.
Runs in a background daemon thread — does not block the main application.

Configuration:
  watched_folder_path in config/main.yaml (can be overridden in local.yaml)

See docs/INGESTION.md §watched-folder.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    from garminlens.ingest.pipeline import IngestPipeline

# File extensions that trigger auto-ingest
_WATCHED_EXTENSIONS = {".fit", ".zip"}

# Brief delay after file creation before reading — gives the OS time to
# finish writing the file (especially for large ZIPs copied from a device).
_FILE_SETTLE_SECONDS = 1.5


class _FITFileEventHandler:
    """
    Watchdog event handler that triggers IngestPipeline on new .fit/.zip files.

    Not instantiated directly — used internally by FolderWatcher.
    """

    def __init__(self, pipeline: "IngestPipeline") -> None:
        self._pipeline = pipeline

    def dispatch(self, event: object) -> None:
        """Dispatch a watchdog FileSystemEvent to the appropriate handler."""
        event_type = getattr(event, "event_type", None)
        is_directory = getattr(event, "is_directory", False)

        if is_directory:
            return

        if event_type in ("created", "modified"):
            path = Path(getattr(event, "src_path", ""))
            self._handle_new_file(path)
        elif event_type == "moved":
            path = Path(getattr(event, "dest_path", ""))
            self._handle_new_file(path)

    def _handle_new_file(self, path: Path) -> None:
        """Ingest a file if it has a supported extension."""
        if path.suffix.lower() not in _WATCHED_EXTENSIONS:
            return

        logger.info(f"Watcher detected new file: {path.name}")

        # Wait for the file to finish writing before reading it
        time.sleep(_FILE_SETTLE_SECONDS)

        if not path.exists():
            logger.debug(f"File disappeared before ingest could start: {path}")
            return

        results = self._pipeline.ingest(path)
        for result in results:
            logger.info(
                f"Auto-ingest result: {path.name} → "
                f"status={result.status.value}, "
                f"activity_id={result.activity_id}"
            )


class FolderWatcher:
    """
    Background filesystem watcher that auto-ingests .fit and .zip files.

    Wraps the watchdog Observer in a daemon thread so it does not prevent
    application shutdown. Safe to call start() / stop() repeatedly.

    Usage:
        watcher = FolderWatcher(pipeline, Path("~/Downloads").expanduser())
        watcher.start()   # Starts background thread
        ...
        watcher.stop()    # Stops cleanly on shutdown
    """

    def __init__(
        self,
        pipeline: "IngestPipeline",
        watch_dir: Path,
    ) -> None:
        """
        Args:
            pipeline: Configured IngestPipeline to call when files are detected.
            watch_dir: Directory to monitor. Must exist before calling start().
        """
        self._pipeline = pipeline
        self._watch_dir = watch_dir
        self._observer: object | None = None
        self._is_running = False

    def start(self) -> None:
        """
        Start the background watchdog observer thread.

        Creates the watched directory if it does not exist.
        Logs a warning and returns immediately if already running.

        Raises:
            ImportError: If watchdog is not installed.
            OSError: If the watch_dir cannot be created or accessed.
        """
        if self._is_running:
            logger.warning("FolderWatcher is already running — ignoring start()")
            return

        try:
            from watchdog.events import FileSystemEventHandler
            from watchdog.observers import Observer
        except ImportError as import_error:
            raise ImportError(
                "watchdog library not installed. "
                "Run: pip install watchdog==5.0.3"
            ) from import_error

        self._watch_dir.mkdir(parents=True, exist_ok=True)

        fit_handler = _FITFileEventHandler(self._pipeline)

        # Build a proper watchdog FileSystemEventHandler subclass at runtime
        # so we avoid importing watchdog at module level (optional dependency).
        class _DynamicHandler(FileSystemEventHandler):  # type: ignore[misc]
            def dispatch(self_inner, event: object) -> None:
                fit_handler.dispatch(event)

        self._observer = Observer()
        self._observer.schedule(  # type: ignore[union-attr]
            _DynamicHandler(),
            str(self._watch_dir),
            recursive=False,
        )
        self._observer.start()  # type: ignore[union-attr]
        self._is_running = True

        logger.info(
            f"FolderWatcher started — monitoring {self._watch_dir} "
            f"for {_WATCHED_EXTENSIONS} files"
        )

    def stop(self) -> None:
        """
        Stop the background watchdog observer thread cleanly.

        Safe to call even if the watcher is not running.
        """
        if not self._is_running or self._observer is None:
            return

        self._observer.stop()  # type: ignore[union-attr]
        self._observer.join()  # type: ignore[union-attr]
        self._observer = None
        self._is_running = False
        logger.info("FolderWatcher stopped")

    @property
    def is_running(self) -> bool:
        """True if the background observer thread is active."""
        return self._is_running


