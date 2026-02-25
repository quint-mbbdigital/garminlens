"""
FIT file parser for GarminLens.

Uses the fitparse library to extract messages from Garmin .fit files.
Produces a FITParsedData dataclass containing raw session, length, HR, and
device metadata fields — before any unit conversion or normalization.

Design principles (see docs/INGESTION.md §parsing):
- Strictly generic: no sport-specific logic here. The normalizer maps activity types.
- Graceful: missing FIT fields return None, never raise.
- Auditable: every raw field captured in `raw_fields` dict per length.

FIT protocol notes:
  - Timestamps: fitparse converts FIT epoch (1989-12-31) to naive UTC datetime.
  - Distance fields: returned in meters (fitparse applies scale/offset from profile).
  - Enum fields (swim_stroke, length_type): returned as strings by fitparse.
  - GPS: position_lat/long in semicircles → multiply by FIT_SEMICIRCLE_TO_DEGREES.

See docs/INGESTION.md, docs/DATA_FLOW.md §step-2.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from loguru import logger

from garminlens.exceptions import ParseError

# FIT file magic bytes at offset 8–11 in the file header.
# Used for fast validation before invoking fitparse.
_FIT_MAGIC = b".FIT"
_FIT_MAGIC_OFFSET = 8
_FIT_HEADER_MIN_BYTES = 12

# GPS semicircle → degrees conversion factor (FIT protocol).
# degrees = semicircles * FIT_SEMICIRCLE_TO_DEGREES
FIT_SEMICIRCLE_TO_DEGREES: float = 180.0 / (2**31)

# FIT swim_stroke enum → internal token string (protocol-level mapping, not business logic).
# Internal token strings must match keys in config/ui/tokens.yaml.
_FIT_SWIM_STROKE_TO_TOKEN: dict[str, str] = {
    # fitparse string values
    "freestyle": "freestyle",
    "backstroke": "backstroke",
    "breaststroke": "breaststroke",
    "butterfly": "butterfly",
    "drill": "drill",
    "mixed": "mixed",
    "im": "mixed",          # Individual medley → treated as mixed
    # Numeric fallbacks (older fitparse versions may return ints as strings)
    "0": "freestyle",
    "1": "backstroke",
    "2": "breaststroke",
    "3": "butterfly",
    "4": "drill",
    "5": "mixed",
    "6": "mixed",
}


@dataclass
class FITParsedData:
    """
    Raw data extracted from a single .fit file, before normalization.

    All numeric fields are in FIT protocol units (meters for distances/speeds,
    seconds for times, etc.) as returned by fitparse after scale/offset.
    Timestamps are naive UTC datetime objects.

    This is an internal data transfer object — not exposed in the API layer.
    """

    raw_fit_hash: str                           # SHA-256 hex digest of the file
    session_fields: dict[str, Any]              # All fields from the FIT session message
    lengths: list[dict[str, Any]]               # One dict per FIT length message
    hr_samples: list[dict[str, Any]]            # One dict per record msg with HR
    device_metadata: dict[str, Any]             # From file_id + device_info messages
    raw_sport: str                              # FIT sport string (e.g. "swimming")
    raw_sub_sport: str | None                   # FIT sub_sport string (e.g. "lap_swimming")
    # Ordered raw FIT field names per length (for provenance)
    length_raw_field_names: list[str] = field(default_factory=list)


class FITParser:
    """
    Parses Garmin .fit files into structured FITParsedData.

    Uses fitparse as the primary parser. Validates magic bytes before parsing.
    Handles corrupt files gracefully — raises ParseError on unrecoverable failures.

    Usage:
        parser = FITParser()
        parsed = parser.parse_fit_file(Path("activity.fit"), raw_fit_hash="abc123...")
    """

    def parse_fit_file(self, fit_path: Path, raw_fit_hash: str) -> FITParsedData:
        """
        Parse a single .fit file and return structured FITParsedData.

        Args:
            fit_path: Absolute path to the .fit file.
            raw_fit_hash: Pre-computed SHA-256 hex digest of the file.

        Returns:
            FITParsedData with all fields populated.

        Raises:
            ParseError: If the file is not a valid FIT file or cannot be parsed.
        """
        logger.debug(f"Parsing FIT file: {fit_path.name}")

        self._validate_magic_bytes(fit_path)

        try:
            import fitparse  # Imported here to make it mockable in tests

            with fitparse.FitFile(str(fit_path)) as fit_file:
                device_metadata = self._extract_device_metadata(fit_file)
                session_fields, raw_sport, raw_sub_sport = self._extract_session(fit_file)
                lengths = self._extract_lengths(fit_file)
                hr_samples = self._extract_hr_samples(fit_file)

        except ImportError as import_error:
            raise ParseError(
                "fitparse library not installed. "
                "Run: pip install fitparse==1.2.0"
            ) from import_error
        except Exception as parse_error:
            raise ParseError(
                f"Failed to parse FIT file {fit_path.name}: {parse_error}"
            ) from parse_error

        logger.info(
            f"Parsed {fit_path.name}: sport={raw_sport}, "
            f"lengths={len(lengths)}, hr_samples={len(hr_samples)}"
        )

        return FITParsedData(
            raw_fit_hash=raw_fit_hash,
            session_fields=session_fields,
            lengths=lengths,
            hr_samples=hr_samples,
            device_metadata=device_metadata,
            raw_sport=raw_sport or "unknown",
            raw_sub_sport=raw_sub_sport,
        )

    # ── Private extraction methods ────────────────────────────────────────────

    def _validate_magic_bytes(self, fit_path: Path) -> None:
        """Validate the FIT file header magic bytes before invoking fitparse."""
        try:
            with fit_path.open("rb") as file_handle:
                header = file_handle.read(_FIT_HEADER_MIN_BYTES)
        except OSError as os_error:
            raise ParseError(f"Cannot read file {fit_path}: {os_error}") from os_error

        if len(header) < _FIT_HEADER_MIN_BYTES:
            raise ParseError(
                f"File too small to be a valid FIT file: {fit_path} "
                f"({len(header)} bytes, need at least {_FIT_HEADER_MIN_BYTES})"
            )

        if header[_FIT_MAGIC_OFFSET : _FIT_MAGIC_OFFSET + 4] != _FIT_MAGIC:
            raise ParseError(
                f"Not a valid FIT file (bad magic bytes at offset {_FIT_MAGIC_OFFSET}): "
                f"{fit_path}. Got {header[_FIT_MAGIC_OFFSET:_FIT_MAGIC_OFFSET+4]!r}"
            )

    def _extract_device_metadata(self, fit_file: Any) -> dict[str, Any]:
        """Extract device identification from file_id and device_info messages."""
        metadata: dict[str, Any] = {}

        for message in fit_file.get_messages("file_id"):
            metadata.update(
                {
                    "manufacturer": _safe_str(message.get_value("manufacturer")),
                    "product": _safe_str(message.get_value("product")),
                    "serial_number": _safe_str(message.get_value("serial_number")),
                    "time_created": _safe_str(message.get_value("time_created")),
                }
            )
            break  # Only process the first file_id message

        # Augment with device_info if available
        for message in fit_file.get_messages("device_info"):
            device_index = message.get_value("device_index")
            # device_index 0 is typically the main unit
            if device_index == 0 or device_index is None:
                firmware = message.get_value("software_version")
                if firmware is not None:
                    metadata["firmware_version"] = str(firmware)
                break

        return metadata

    def _extract_session(
        self, fit_file: Any
    ) -> tuple[dict[str, Any], str, str | None]:
        """
        Extract fields from the FIT session message.

        Returns:
            Tuple of (session_fields_dict, raw_sport_string, raw_sub_sport_string).

        Raises:
            ParseError: If no session message is found (corrupt or incomplete FIT).
        """
        sessions = list(fit_file.get_messages("session"))
        if not sessions:
            raise ParseError(
                "FIT file contains no session message. "
                "The file may be incomplete or not an activity file."
            )

        session = sessions[0]  # Use the first session (most FIT files have exactly one)
        if len(sessions) > 1:
            logger.warning(
                f"FIT file has {len(sessions)} session messages; using the first one"
            )

        fields: dict[str, Any] = {}
        for fit_field in session:
            if fit_field.value is not None:
                fields[fit_field.name] = fit_field.value

        raw_sport = _safe_str(session.get_value("sport")) or "unknown"
        raw_sub_sport = _safe_str(session.get_value("sub_sport"))

        return fields, raw_sport, raw_sub_sport

    def _extract_lengths(self, fit_file: Any) -> list[dict[str, Any]]:
        """
        Extract per-length records from FIT length messages.

        Each returned dict contains:
            is_active, stroke_type, time_seconds, stroke_count,
            avg_speed_mps, start_time, raw_fields (all FIT fields).
        """
        lengths: list[dict[str, Any]] = []

        for message in fit_file.get_messages("length"):
            # Determine active vs rest length
            length_type_raw = message.get_value("length_type")
            event_type_raw = message.get_value("event_type")

            if length_type_raw is not None:
                is_active = str(length_type_raw).lower() == "active"
            elif event_type_raw is not None:
                is_active = str(event_type_raw).lower() in ("active", "start")
            else:
                is_active = True  # Assume active if we can't determine

            # Stroke type (swimming-specific; None for non-swim activities)
            swim_stroke_raw = message.get_value("swim_stroke")
            stroke_type = _map_swim_stroke(swim_stroke_raw)

            # Time duration: prefer total_elapsed_time, fall back to total_timer_time
            time_seconds = message.get_value("total_elapsed_time")
            if time_seconds is None:
                time_seconds = message.get_value("total_timer_time")

            # Capture ALL raw FIT fields for forensic audit
            raw_fields: dict[str, Any] = {}
            for fit_field in message:
                if fit_field.value is not None:
                    raw_fields[fit_field.name] = _serialize_fit_value(fit_field.value)

            lengths.append(
                {
                    "is_active": is_active,
                    "stroke_type": stroke_type,
                    "time_seconds": _safe_float(time_seconds),
                    "stroke_count": _safe_int(message.get_value("total_strokes")),
                    "avg_speed_mps": _safe_float(message.get_value("avg_speed")),
                    "start_time": message.get_value("start_time"),
                    "raw_fields": raw_fields,
                }
            )

        return lengths

    def _extract_hr_samples(self, fit_file: Any) -> list[dict[str, Any]]:
        """
        Extract heart-rate samples from FIT record messages.

        Skips records with no heart_rate value. Converts GPS semicircles to degrees.
        """
        hr_samples: list[dict[str, Any]] = []

        for message in fit_file.get_messages("record"):
            hr_bpm = _safe_int(message.get_value("heart_rate"))
            if hr_bpm is None:
                continue  # Skip records with no HR data

            timestamp = message.get_value("timestamp")
            position_lat_semi = message.get_value("position_lat")
            position_lon_semi = message.get_value("position_long")

            hr_samples.append(
                {
                    "timestamp": timestamp,
                    "hr_bpm": hr_bpm,
                    "position_lat": (
                        position_lat_semi * FIT_SEMICIRCLE_TO_DEGREES
                        if position_lat_semi is not None
                        else None
                    ),
                    "position_lon": (
                        position_lon_semi * FIT_SEMICIRCLE_TO_DEGREES
                        if position_lon_semi is not None
                        else None
                    ),
                }
            )

        return hr_samples


# ── Module-level helpers ───────────────────────────────────────────────────────


def _map_swim_stroke(raw_value: Any) -> str | None:
    """Map a FIT swim_stroke value (string or int) to an internal token string."""
    if raw_value is None:
        return None
    token = _FIT_SWIM_STROKE_TO_TOKEN.get(str(raw_value).lower())
    if token is None:
        logger.debug(f"Unknown swim_stroke value {raw_value!r}; defaulting to 'unknown'")
        return "unknown"
    return token


def _safe_float(value: Any) -> float | None:
    """Convert a value to float, returning None on failure."""
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_int(value: Any) -> int | None:
    """Convert a value to int, returning None on failure."""
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _safe_str(value: Any) -> str | None:
    """Convert a value to str, returning None for None inputs."""
    return str(value) if value is not None else None


def _serialize_fit_value(value: Any) -> Any:
    """
    Convert a FIT field value to a JSON-serializable type.

    fitparse can return datetime objects and other non-JSON types
    that need conversion before storing in the raw_fields JSON column.
    """
    from datetime import datetime

    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (int, float, str, bool, type(None))):
        return value
    return str(value)  # Fallback for enums, tuples, etc.
