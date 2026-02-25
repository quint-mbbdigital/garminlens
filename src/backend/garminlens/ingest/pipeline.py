"""
Ingestion pipeline orchestrator for GarminLens.

IngestPipeline ties together all ingestion sub-components into a single
end-to-end flow: file → parse → dedupe → quality check → normalize → store → hooks.

Public API:
    pipeline.ingest(path) -> list[IngestResultModel]

Accepts .fit files (single activity) or .zip files (Garmin export bundle with
multiple .fit files). Returns one IngestResultModel per .fit file processed.

Error handling:
  - ParseError  → quarantine file, return QUARANTINED
  - QualityGateError → quarantine file, return QUARANTINED
  - DuplicateActivityError → return DUPLICATE (not an error)
  - Any other exception → log ERROR, return QUARANTINED (fail-safe)

See docs/INGESTION.md for the full step-by-step sequence.
See docs/DATA_FLOW.md §detailed-step-sequence.
"""

from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path

import duckdb
from loguru import logger

from garminlens.config.models import ConfigModel
from garminlens.exceptions import (
    DuplicateActivityError,
    ParseError,
    QualityGateError,
    StorageError,
)
from garminlens.ingest.deduplicator import Deduplicator, DuplicateStatus
from garminlens.ingest.extractor import ZIPExtractor
from garminlens.ingest.hooks import PostIngestHooks
from garminlens.ingest.normalizer import Normalizer
from garminlens.ingest.parser import FITParser
from garminlens.ingest.storage import IngestStorage
from garminlens.models.ingest import IngestResultModel, IngestStatus
from garminlens.utils.hashing import compute_file_hash_sha256
from garminlens.utils.quality import QualityChecker


class IngestPipeline:
    """
    End-to-end ingestion pipeline for .fit and .zip files.

    Instantiate once at application startup and reuse across all ingest calls.
    All sub-components are injected for testability.

    Usage:
        pipeline = IngestPipeline.create(connection, config)
        results = pipeline.ingest(Path("activity.fit"))
        results = pipeline.ingest(Path("garmin_export.zip"))
    """

    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
        config: ConfigModel,
        parser: FITParser,
        extractor: ZIPExtractor,
        deduplicator: Deduplicator,
        normalizer: Normalizer,
        quality_checker: QualityChecker,
        storage: IngestStorage,
        hooks: PostIngestHooks,
        quarantine_dir: Path,
    ) -> None:
        self._conn = connection
        self._config = config
        self._parser = parser
        self._extractor = extractor
        self._deduplicator = deduplicator
        self._normalizer = normalizer
        self._quality_checker = quality_checker
        self._storage = storage
        self._hooks = hooks
        self._quarantine_dir = quarantine_dir
        self._quarantine_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def create(
        cls,
        connection: duckdb.DuckDBPyConnection,
        config: ConfigModel,
        project_root: Path,
    ) -> "IngestPipeline":
        """
        Factory method — build a fully wired IngestPipeline from config.

        Args:
            connection: Open DuckDB connection.
            config: Loaded ConfigModel.
            project_root: Root of the GarminLens project (parent of config/).

        Returns:
            Ready-to-use IngestPipeline instance.
        """
        raw_vault_dir = project_root / config.main.raw_vault_directory
        quarantine_dir = project_root / config.main.quarantine_directory

        return cls(
            connection=connection,
            config=config,
            parser=FITParser(),
            extractor=ZIPExtractor(),
            deduplicator=Deduplicator(connection),
            normalizer=Normalizer(config),
            quality_checker=QualityChecker(config.quality_checks),
            storage=IngestStorage(connection, config, raw_vault_dir),
            hooks=PostIngestHooks(connection, config),
            quarantine_dir=quarantine_dir,
        )

    # ── Public API ────────────────────────────────────────────────────────────

    def ingest(self, file_path: Path) -> list[IngestResultModel]:
        """
        Ingest a single .fit file or a .zip bundle.

        Args:
            file_path: Path to a .fit or .zip file.

        Returns:
            List of IngestResultModel — one entry per .fit file processed.
            Never raises — errors are captured in IngestResultModel.status.
        """
        suffix = file_path.suffix.lower()

        if suffix == ".zip":
            return self._ingest_zip(file_path)
        elif suffix == ".fit":
            return [self._ingest_fit(file_path)]
        else:
            logger.error(
                f"Unsupported file type: {file_path.suffix}. "
                f"Only .fit and .zip files are supported."
            )
            return [
                IngestResultModel(
                    activity_id=None,
                    source_path=str(file_path),
                    status=IngestStatus.QUARANTINED,
                    elapsed_seconds=0.0,
                    message=f"Unsupported file type: {file_path.suffix}",
                )
            ]

    # ── ZIP handling ──────────────────────────────────────────────────────────

    def _ingest_zip(self, zip_path: Path) -> list[IngestResultModel]:
        """Extract .fit files from a ZIP and ingest each one."""
        logger.info(f"Ingesting ZIP bundle: {zip_path.name}")
        results: list[IngestResultModel] = []

        try:
            with tempfile.TemporaryDirectory(prefix="garminlens_zip_") as tmp_dir:
                fit_paths = self._extractor.extract_fit_files(zip_path, Path(tmp_dir))

                if not fit_paths:
                    return [
                        IngestResultModel(
                            activity_id=None,
                            source_path=str(zip_path),
                            status=IngestStatus.QUARANTINED,
                            elapsed_seconds=0.0,
                            message="No valid .fit files found in ZIP archive.",
                        )
                    ]

                for fit_path in fit_paths:
                    result = self._ingest_fit(fit_path, source_label=zip_path.name)
                    results.append(result)

        except ParseError as parse_error:
            logger.error(f"Failed to open ZIP {zip_path.name}: {parse_error}")
            results.append(
                IngestResultModel(
                    activity_id=None,
                    source_path=str(zip_path),
                    status=IngestStatus.QUARANTINED,
                    elapsed_seconds=0.0,
                    message=str(parse_error),
                )
            )

        return results

    # ── Single FIT file pipeline ──────────────────────────────────────────────

    def _ingest_fit(
        self,
        fit_path: Path,
        source_label: str | None = None,
    ) -> IngestResultModel:
        """
        Run the full ingest pipeline for a single .fit file.

        Steps:
          1. Compute SHA-256 hash
          2. Check for duplicate (hash already in DB)
          3. Parse FIT messages
          4. Run hard quality checks (quarantine on failure)
          5. Normalize to SI units + detect pool
          6. Run soft quality checks (collect flags)
          7. Store to DB + raw vault
          8. Post-ingest hooks (cache invalidation, structured log)

        Args:
            fit_path: Path to the .fit file.
            source_label: Display name for logs (e.g. ZIP filename). Defaults to fit_path.name.

        Returns:
            IngestResultModel with status, flags, and timing.
        """
        start_time = time.monotonic()
        source_path = source_label or str(fit_path)
        logger.info(f"Ingesting FIT: {fit_path.name}")

        try:
            # ── Step 1: Hash ─────────────────────────────────────────────────
            raw_fit_hash = compute_file_hash_sha256(fit_path)

            # ── Step 2: Deduplication ─────────────────────────────────────────
            dup_status, existing_id = self._deduplicator.check(raw_fit_hash)
            if dup_status == DuplicateStatus.DUPLICATE:
                elapsed = time.monotonic() - start_time
                logger.info(
                    f"Duplicate detected: {fit_path.name} matches "
                    f"activity_id={existing_id} (skipped)"
                )
                return IngestResultModel(
                    activity_id=existing_id,
                    source_path=source_path,
                    status=IngestStatus.DUPLICATE,
                    elapsed_seconds=elapsed,
                    message=f"Already imported as {existing_id}",
                    metadata={"raw_fit_hash": raw_fit_hash},
                )

            # ── Step 3: Parse ─────────────────────────────────────────────────
            parsed = self._parser.parse_fit_file(fit_path, raw_fit_hash)

            # ── Step 4: Hard quality checks ───────────────────────────────────
            self._quality_checker.run_hard_checks(
                parsed.lengths, activity_id=f"hash:{raw_fit_hash[:8]}"
            )

            # ── Step 5: Normalize ─────────────────────────────────────────────
            normalised = self._normalizer.normalize(parsed, raw_fit_hash)
            activity = normalised.activity

            # ── Step 6: Soft quality checks ───────────────────────────────────
            flags = self._quality_checker.run_soft_checks(
                parsed.lengths, activity_id=activity.activity_id
            )
            # Pool confidence is only meaningful for activities that use lengths
            # (e.g. swimming). Skip for GPS-based activities like running.
            activity_cfg = self._config.activities.activities.get(activity.activity_type)
            if activity_cfg is None or activity_cfg.supports_lengths:
                flags.extend(
                    self._quality_checker.check_pool_confidence(normalised.pool_confidence)
                )
            flags.extend(
                self._quality_checker.check_hr_samples(
                    [s["hr_bpm"] for s in normalised.hr_samples]
                )
            )
            activity.metadata["quality_flags"] = flags

            # ── Step 7: Store ─────────────────────────────────────────────────
            self._storage.store_activity(activity)
            self._storage.store_lengths(normalised.lengths, activity.activity_type)
            self._storage.store_hr_samples(normalised.hr_samples)
            self._storage.store_raw_vault(fit_path, activity.activity_id, raw_fit_hash)

            # ── Step 8: Post-ingest hooks ─────────────────────────────────────
            elapsed = time.monotonic() - start_time
            self._hooks.invalidate_cache(activity.activity_id, activity.activity_type)
            self._hooks.emit_ingest_event(
                activity_id=activity.activity_id,
                status=IngestStatus.INGESTED,
                elapsed_seconds=elapsed,
                quality_flags=flags,
            )

            return IngestResultModel(
                activity_id=activity.activity_id,
                source_path=source_path,
                status=IngestStatus.INGESTED,
                quality_flags=flags,
                elapsed_seconds=elapsed,
                metadata={
                    "raw_fit_hash": raw_fit_hash,
                    "pool_length_m": normalised.pool_length_m,
                    "pool_confidence": normalised.pool_confidence,
                    "activity_type": activity.activity_type,
                },
            )

        except QualityGateError as quality_error:
            elapsed = time.monotonic() - start_time
            logger.error(
                f"Hard quality check failed for {fit_path.name}: {quality_error}"
            )
            self._move_to_quarantine(fit_path)
            return IngestResultModel(
                activity_id=None,
                source_path=source_path,
                status=IngestStatus.QUARANTINED,
                elapsed_seconds=elapsed,
                message=str(quality_error),
            )

        except DuplicateActivityError as dup_error:
            # Raised internally when hash matches a different activity_id (extremely rare)
            elapsed = time.monotonic() - start_time
            return IngestResultModel(
                activity_id=dup_error.existing_activity_id,
                source_path=source_path,
                status=IngestStatus.DUPLICATE,
                elapsed_seconds=elapsed,
                message=str(dup_error),
            )

        except ParseError as parse_error:
            elapsed = time.monotonic() - start_time
            logger.error(f"Parse failed for {fit_path.name}: {parse_error}")
            self._move_to_quarantine(fit_path)
            return IngestResultModel(
                activity_id=None,
                source_path=source_path,
                status=IngestStatus.QUARANTINED,
                elapsed_seconds=elapsed,
                message=str(parse_error),
            )

        except (StorageError, Exception) as unexpected_error:
            elapsed = time.monotonic() - start_time
            logger.exception(
                f"Unexpected error ingesting {fit_path.name}: {unexpected_error}"
            )
            self._move_to_quarantine(fit_path)
            return IngestResultModel(
                activity_id=None,
                source_path=source_path,
                status=IngestStatus.QUARANTINED,
                elapsed_seconds=elapsed,
                message=f"Unexpected error: {unexpected_error}",
            )

    # ── Quarantine ────────────────────────────────────────────────────────────

    def _move_to_quarantine(self, fit_path: Path) -> None:
        """Copy a problematic .fit file to data/quarantine/ for manual inspection."""
        if not fit_path.exists():
            return
        try:
            quarantine_dest = self._quarantine_dir / fit_path.name
            # Avoid name collision by appending a timestamp if needed
            if quarantine_dest.exists():
                stamp = str(int(time.time()))
                quarantine_dest = self._quarantine_dir / f"{fit_path.stem}_{stamp}{fit_path.suffix}"
            shutil.copy2(str(fit_path), str(quarantine_dest))
            logger.warning(f"File quarantined: {quarantine_dest}")
        except OSError as copy_error:
            logger.error(f"Failed to quarantine {fit_path}: {copy_error}")
