"""
Loguru logging configuration for GarminLens.

Call configure_logging() once at application startup (in main.py or CLI entry).
All subsequent Loguru calls throughout the codebase will use the configured sink.

Two modes (from config/main.yaml#log_format):
  console — colored, human-readable output for development
  json    — structured JSON lines for production log aggregation

See docs/TECHNICAL_STANDARDS.md §3 (Logging).
"""

from __future__ import annotations

import sys

from loguru import logger

# Default console format: timestamp | level | module:line | message
_CONSOLE_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{line}</cyan> | "
    "{message}"
)

# JSON format: let Loguru serialize — each log line is a JSON object.
# Structured fields (activity_id, metric_id, etc.) go in the `extra` dict.
_JSON_FORMAT = "{message}"


def configure_logging(log_level: str = "INFO", json_mode: bool = False) -> None:
    """
    Configure Loguru for the GarminLens application.

    Removes Loguru's default handler and installs a single configured sink.
    Safe to call multiple times — each call replaces the previous configuration.

    Args:
        log_level: Minimum log level to emit. One of DEBUG, INFO, WARNING, ERROR.
                   Must match a value from config/main.yaml#log_level.
        json_mode: If True, emit newline-delimited JSON (production mode).
                   If False, emit colorised console output (development mode).

    Raises:
        ValueError: If log_level is not a recognised Loguru level string.
    """
    # Remove all existing handlers (including Loguru's default stderr handler)
    logger.remove()

    if json_mode:
        logger.add(
            sys.stdout,
            level=log_level.upper(),
            format=_JSON_FORMAT,
            serialize=True,   # Loguru built-in JSON serialization
            backtrace=True,
            diagnose=False,   # Off in production — avoids leaking local vars
            enqueue=False,
        )
    else:
        logger.add(
            sys.stderr,
            level=log_level.upper(),
            format=_CONSOLE_FORMAT,
            colorize=True,
            backtrace=True,
            diagnose=True,    # Show variable values in tracebacks (dev only)
            enqueue=False,
        )

    logger.debug(
        f"Logging configured — level={log_level.upper()}, "
        f"mode={'json' if json_mode else 'console'}"
    )
