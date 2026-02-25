"""
ZIP extractor for GarminLens ingestion.

Garmin Connect export ZIPs can contain multiple .fit files plus XML summaries.
This module unpacks ZIPs and yields only valid .fit file paths.

See docs/INGESTION.md §extraction.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

from loguru import logger

from garminlens.exceptions import ParseError

# FIT magic bytes for fast validation after extraction
_FIT_MAGIC = b".FIT"
_FIT_MAGIC_OFFSET = 8


class ZIPExtractor:
    """
    Extracts .fit files from a Garmin export ZIP archive.

    Skips non-.fit entries (XML summaries, images, etc.).
    Validates each extracted file's magic bytes before returning it.

    Usage:
        extractor = ZIPExtractor()
        fit_paths = extractor.extract_fit_files(zip_path, temp_dir)
    """

    def extract_fit_files(
        self,
        zip_path: Path,
        output_dir: Path,
    ) -> list[Path]:
        """
        Extract all valid .fit files from a ZIP archive to output_dir.

        Args:
            zip_path: Path to the .zip file.
            output_dir: Directory to extract .fit files into (must exist).

        Returns:
            List of paths to extracted .fit files (may be empty if none found).

        Raises:
            ParseError: If the ZIP file is corrupt or cannot be opened.
        """
        if not zip_path.exists():
            raise ParseError(f"ZIP file not found: {zip_path}")

        if not zipfile.is_zipfile(str(zip_path)):
            raise ParseError(
                f"Not a valid ZIP file: {zip_path}. "
                f"Expected a Garmin export .zip archive."
            )

        extracted_paths: list[Path] = []
        skipped_count = 0

        try:
            with zipfile.ZipFile(str(zip_path), "r") as zip_archive:
                fit_entries = [
                    entry
                    for entry in zip_archive.namelist()
                    if entry.lower().endswith(".fit")
                ]

                logger.debug(
                    f"ZIP {zip_path.name}: {len(fit_entries)} .fit entries, "
                    f"{len(zip_archive.namelist()) - len(fit_entries)} other entries skipped"
                )

                for entry_name in fit_entries:
                    output_path = output_dir / Path(entry_name).name

                    # Handle name collisions from nested ZIP structures
                    if output_path.exists():
                        stem = output_path.stem
                        suffix = output_path.suffix
                        output_path = output_dir / f"{stem}_{len(extracted_paths)}{suffix}"

                    try:
                        zip_archive.extract(entry_name, path=str(output_dir))
                        # Resolve actual extraction path (preserves ZIP directory structure)
                        extracted_at = output_dir / entry_name
                        if extracted_at != output_path and extracted_at.exists():
                            extracted_at.rename(output_path)
                    except Exception as extract_error:
                        logger.warning(
                            f"Failed to extract {entry_name} from {zip_path.name}: "
                            f"{extract_error} — skipping"
                        )
                        skipped_count += 1
                        continue

                    if not self._has_valid_fit_magic(output_path):
                        logger.warning(
                            f"Extracted file {entry_name} has invalid FIT magic bytes — skipping"
                        )
                        output_path.unlink(missing_ok=True)
                        skipped_count += 1
                        continue

                    extracted_paths.append(output_path)

        except zipfile.BadZipFile as bad_zip:
            raise ParseError(
                f"Corrupt ZIP file: {zip_path}: {bad_zip}"
            ) from bad_zip

        logger.info(
            f"Extracted {len(extracted_paths)} valid .fit files from {zip_path.name} "
            f"({skipped_count} entries skipped)"
        )

        if not extracted_paths:
            logger.warning(
                f"No valid .fit files found in {zip_path.name}. "
                f"The ZIP may contain only summary files."
            )

        return extracted_paths

    def _has_valid_fit_magic(self, fit_path: Path) -> bool:
        """
        Check if a file starts with the FIT header magic bytes.

        Args:
            fit_path: Path to the file to check.

        Returns:
            True if magic bytes are valid, False otherwise.
        """
        try:
            with fit_path.open("rb") as file_handle:
                header = file_handle.read(_FIT_MAGIC_OFFSET + 4)
            return (
                len(header) >= _FIT_MAGIC_OFFSET + 4
                and header[_FIT_MAGIC_OFFSET : _FIT_MAGIC_OFFSET + 4] == _FIT_MAGIC
            )
        except OSError:
            return False
