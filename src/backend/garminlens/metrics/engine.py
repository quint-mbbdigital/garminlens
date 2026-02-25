"""
Metric computation engine for GarminLens.

Reads raw lengths from DuckDB, applies all config-defined formulas via Polars,
writes derived values back to the DB (lengths_swim + computed_metrics).

Computation order (important — later metrics depend on earlier ones):
  1. Load raw lengths for activity_id → pl.DataFrame
  2. Compute all "length" category metrics → add columns to DataFrame
  3. UPDATE lengths_swim with computed length-level values (pace, swolf, dps_m)
  4. Compute all "session" category metrics (using enriched DataFrame)
  5. INSERT/UPDATE rows in computed_metrics
  6. Return list[MetricValueModel]

Custom UDFs (formula: "custom:*") are looked up in MetricRegistry.

See docs/METRICS.md, docs/DATA_FLOW.md §step-4.
See docs/DATA_MODEL.md §5 (computed_metrics table).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import duckdb
import polars as pl
from loguru import logger

from garminlens.config.models import ConfigModel, MetricConfig
from garminlens.exceptions import MetricComputationError, StorageError
from garminlens.metrics.formulas import FormulaEvaluator
from garminlens.metrics.registry import MetricRegistry
from garminlens.models.metric import MetricValueModel
from garminlens.utils.provenance import build_provenance, serialize_provenance

# Maps metric_id → lengths_swim column name for the subset of length-level
# metrics that are stored directly in the lengths table (not just computed_metrics).
# All other metrics go only to computed_metrics.
_LENGTH_COLUMN_MAP: dict[str, str] = {
    "pace_per_100m": "pace_seconds_per_100m",
    "swolf": "swolf",
    "dps_m": "dps_m",
    "cadence": "cadence",
}


class MetricEngine:
    """
    Computes and caches all config-driven metrics for a single activity.

    Instantiate once at application startup and reuse.

    Usage:
        engine = MetricEngine(connection, config)
        metric_values = engine.compute_for_activity("swim_20260220T143000_abc123")
    """

    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
        config: ConfigModel,
    ) -> None:
        """
        Args:
            connection: Open DuckDB connection.
            config: Loaded ConfigModel — metric definitions from config/metrics/*.yaml.
        """
        self._conn = connection
        self._config = config
        self._registry = MetricRegistry(config)
        self._evaluator = FormulaEvaluator()

    def compute_for_activity(self, activity_id: str) -> list[MetricValueModel]:
        """
        Compute all configured metrics for a single activity and persist them.

        For activities with supports_lengths=True (e.g. swim): loads per-length rows,
        computes length-level then session-level metrics from the lengths DataFrame.

        For activities with supports_lengths=False (e.g. run): loads a single-row
        DataFrame from the activities table + hr_samples aggregates, then computes
        only the session-level metrics whose source_fields are present in that row.

        Args:
            activity_id: The activity to compute metrics for.

        Returns:
            List of MetricValueModel — one entry per successfully computed metric.

        Raises:
            MetricComputationError: If loading data or writing results fails fatally.
        """
        logger.info(f"Computing metrics for activity_id={activity_id}")

        # 1. Load raw lengths
        df = self._load_lengths(activity_id)
        if df.is_empty():
            # Non-length activity (e.g. run) — fall back to activity-row path
            activity_type = self._get_activity_type(activity_id)
            activity_cfg = self._config.activities.activities.get(activity_type)
            if activity_cfg is not None and not activity_cfg.supports_lengths:
                return self._compute_for_activity_row(activity_id)
            logger.warning(f"No lengths found for activity_id={activity_id} — skipping metrics")
            return []

        # 2. Compute length-level metrics → enrich DataFrame
        df = self._compute_length_metrics(df, activity_id)

        # 3. Update lengths_swim with computed derived columns
        self._update_lengths_swim(df, activity_id)

        # 4. Compute session-level metrics
        session_results = self._compute_session_metrics(df, activity_id)

        # 5. Persist session metrics to computed_metrics
        self._write_computed_metrics(session_results)

        logger.info(
            f"Metrics computed for activity_id={activity_id}: "
            f"{len(session_results)} session metrics"
        )
        return session_results

    # ── Data loading ──────────────────────────────────────────────────────────

    def _load_lengths(self, activity_id: str) -> pl.DataFrame:
        """Load all lengths rows for an activity into a Polars DataFrame."""
        try:
            activity_type = self._get_activity_type(activity_id)
            activity_cfg = self._config.activities.activities.get(activity_type)
            if activity_cfg is None or not activity_cfg.supports_lengths:
                return pl.DataFrame()
            length_table = activity_cfg.length_table
            if not length_table:
                return pl.DataFrame()

            result = self._conn.execute(
                f"SELECT * FROM {length_table} WHERE activity_id = ? ORDER BY length_number",
                [activity_id],
            )
            columns = [desc[0] for desc in result.description]
            rows = result.fetchall()
            if not rows:
                return pl.DataFrame()
            # Build column-oriented dict for Polars
            col_data: dict[str, list] = {col: [] for col in columns}
            for row in rows:
                for col, val in zip(columns, row):
                    col_data[col].append(val)
            return pl.DataFrame(col_data)
        except MetricComputationError:
            raise
        except Exception as load_error:
            raise MetricComputationError(
                f"Failed to load lengths for activity_id={activity_id}: {load_error}"
            ) from load_error

    def _get_activity_type(self, activity_id: str) -> str:
        """Look up activity_type from the activities table."""
        row = self._conn.execute(
            "SELECT activity_type FROM activities WHERE activity_id = ?",
            [activity_id],
        ).fetchone()
        if row is None:
            raise MetricComputationError(
                f"Activity not found in DB: activity_id={activity_id}"
            )
        return str(row[0])

    def _load_activity_row(self, activity_id: str) -> pl.DataFrame:
        """
        Load the activities table row + hr_samples aggregates into a single-row DataFrame.

        Used by _compute_for_activity_row() for non-length activity types (e.g. run).
        Column names match the source_fields declared in config/metrics/run.yaml:
          - duration_seconds, distance_m — from activities table
          - avg_hr_bpm                   — from AVG(hr_bpm) in hr_samples (optional)

        Returns an empty DataFrame if the activity is not found.
        """
        try:
            result = self._conn.execute(
                """
                SELECT activity_id, activity_type, start_ts, end_ts,
                       duration_seconds, distance_m
                FROM activities
                WHERE activity_id = ?
                """,
                [activity_id],
            )
            cols = [d[0] for d in result.description]
            row = result.fetchone()
            if row is None:
                return pl.DataFrame()

            data: dict[str, list] = {col: [val] for col, val in zip(cols, row)}

            # Aggregate hr_samples so run_avg_hr_bpm metric can compute.
            # Column named avg_hr_bpm (not hr_avg_bpm) to distinguish from the
            # per-length hr_avg_bpm column used by swim common.yaml metrics.
            hr_result = self._conn.execute(
                "SELECT AVG(hr_bpm) FROM hr_samples WHERE activity_id = ?",
                [activity_id],
            )
            hr_row = hr_result.fetchone()
            avg_hr = float(hr_row[0]) if hr_row and hr_row[0] is not None else None
            data["avg_hr_bpm"] = [avg_hr]

            return pl.DataFrame(data)
        except Exception as load_error:
            raise MetricComputationError(
                f"Failed to load activity row for activity_id={activity_id}: {load_error}"
            ) from load_error

    def _compute_for_activity_row(self, activity_id: str) -> list[MetricValueModel]:
        """
        Compute session metrics for non-length activities (e.g. run).

        Builds a single-row DataFrame from the activities table + hr_samples,
        then runs _compute_session_metrics (which skips metrics whose source_fields
        are absent — swim-specific metrics are silently dropped).
        """
        logger.info(
            f"Computing activity-row metrics for activity_id={activity_id} "
            f"(supports_lengths=False)"
        )
        df = self._load_activity_row(activity_id)
        if df.is_empty():
            logger.warning(
                f"Activity row not found for activity_id={activity_id} — skipping metrics"
            )
            return []

        session_results = self._compute_session_metrics(df, activity_id)
        self._write_computed_metrics(session_results)
        logger.info(
            f"Activity-row metrics computed for activity_id={activity_id}: "
            f"{len(session_results)} metrics"
        )
        return session_results

    # ── Length-level computation ───────────────────────────────────────────────

    def _compute_length_metrics(
        self, df: pl.DataFrame, activity_id: str
    ) -> pl.DataFrame:
        """
        Apply all "length" category metric formulas to the DataFrame.

        Each formula adds a new column named by metric_id.
        Optional metrics that fail due to missing source columns are skipped with a warning.
        """
        length_metrics = self._registry.metrics_by_category("length")

        for metric_id, metric in length_metrics:
            if metric.formula.startswith("custom:"):
                logger.debug(f"Skipping custom length metric {metric_id!r} (not yet supported)")
                continue

            # Check required source fields are present
            missing = [f for f in metric.source_fields if f not in df.columns]
            if missing:
                if metric.optional:
                    logger.debug(
                        f"Skipping optional metric {metric_id!r}: "
                        f"missing columns {missing}"
                    )
                    continue
                logger.warning(
                    f"Required columns {missing} missing for metric {metric_id!r} "
                    f"(activity_id={activity_id})"
                )
                continue

            try:
                df = self._evaluator.apply_length_formula(metric.formula, df, metric_id)
            except MetricComputationError as compute_error:
                if metric.optional:
                    logger.debug(f"Optional metric {metric_id!r} skipped: {compute_error}")
                else:
                    logger.warning(f"Metric {metric_id!r} failed: {compute_error}")

        return df

    # ── DB update for length-level columns ────────────────────────────────────

    def _update_lengths_swim(self, df: pl.DataFrame, activity_id: str) -> None:
        """
        UPDATE lengths_swim rows with computed derived column values.

        Only updates columns defined in _LENGTH_COLUMN_MAP that are present
        in the enriched DataFrame.
        """
        columns_to_update = {
            metric_id: col_name
            for metric_id, col_name in _LENGTH_COLUMN_MAP.items()
            if metric_id in df.columns
        }

        if not columns_to_update:
            return

        activity_type = self._get_activity_type(activity_id)
        length_table = self._config.activities.activities[activity_type].length_table

        rows: list[list[Any]] = []
        for row in df.iter_rows(named=True):
            if not row.get("is_active"):
                continue  # Don't overwrite rest-length derived values with None
            param_row = [
                _safe_float(row.get(mid)) for mid in columns_to_update
            ] + [row["length_id"]]
            rows.append(param_row)

        if not rows:
            return

        set_clause = ", ".join(
            f"{col_name} = ?" for col_name in columns_to_update.values()
        )
        try:
            self._conn.executemany(
                f"UPDATE {length_table} SET {set_clause} WHERE length_id = ?",
                rows,
            )
            logger.debug(
                f"Updated {len(rows)} rows in {length_table} "
                f"with derived metrics {list(columns_to_update.values())}"
            )
        except Exception as db_error:
            raise StorageError(
                f"Failed to update derived metrics in {length_table}: {db_error}"
            ) from db_error

    # ── Session-level computation ─────────────────────────────────────────────

    def _compute_session_metrics(
        self, df: pl.DataFrame, activity_id: str
    ) -> list[MetricValueModel]:
        """
        Compute all "session" category metrics from the enriched lengths DataFrame.

        Handles both formula-based metrics (via FormulaEvaluator) and custom UDFs.
        """
        results: list[MetricValueModel] = []
        computed_at = datetime.now(timezone.utc)

        for metric_id, metric in self._registry.metrics_by_category("session"):
            # Skip metrics whose source fields are absent from this DataFrame.
            # This silently drops activity-type-specific metrics (e.g. swim
            # session metrics that reference is_active/swolf won't run for runs).
            missing_fields = [f for f in metric.source_fields if f not in df.columns]
            if missing_fields:
                logger.debug(
                    f"Session metric {metric_id!r} skipped: "
                    f"columns {missing_fields} not in DataFrame"
                )
                continue

            try:
                value, value_json = self._evaluate_session_metric(
                    metric_id, metric, df
                )
            except Exception as compute_error:
                if metric.optional:
                    logger.debug(f"Optional session metric {metric_id!r} skipped: {compute_error}")
                    continue
                logger.warning(
                    f"Session metric {metric_id!r} failed for "
                    f"activity_id={activity_id}: {compute_error}"
                )
                continue

            provenance = build_provenance(
                source_fields=metric.source_fields,
                transforms=[metric.formula],
                config_version=self._config.main.config_version,
            )

            results.append(
                MetricValueModel(
                    activity_id=activity_id,
                    metric_id=metric_id,
                    value=value,
                    value_json=value_json,
                    category="session",
                    computed_at=computed_at,
                    provenance=serialize_provenance(provenance),
                )
            )

        return results

    def _evaluate_session_metric(
        self,
        metric_id: str,
        metric: MetricConfig,
        df: pl.DataFrame,
    ) -> tuple[float | None, dict | None]:
        """
        Evaluate a single session metric, returning (scalar_value, json_value).

        For standard formulas: scalar_value is a float, json_value is None.
        For custom UDFs returning dicts: scalar_value is None, json_value is a dict.
        """
        if metric.formula.startswith("custom:"):
            udf_name = metric.formula[7:]
            udf_fn = self._registry.get_udf(udf_name)
            if udf_fn is None:
                raise MetricComputationError(
                    f"Custom UDF '{udf_name}' is not registered. "
                    f"Register it in metrics/registry.py."
                )
            result = udf_fn(df, self._config)
            if isinstance(result, dict):
                return None, result
            return _safe_float(result), None

        # Standard Polars formula
        scalar = self._evaluator.apply_session_formula(metric.formula, df, metric_id)
        return scalar, None

    # ── computed_metrics persistence ──────────────────────────────────────────

    def _write_computed_metrics(self, results: list[MetricValueModel]) -> None:
        """Insert or update rows in the computed_metrics table."""
        if not results:
            return

        rows = [
            [
                result.id,
                result.activity_id,
                result.metric_id,
                result.value,
                json.dumps(result.value_json) if result.value_json is not None else None,
                result.category,
                result.computed_at,
                json.dumps(result.provenance),
            ]
            for result in results
        ]

        try:
            self._conn.executemany(
                """
                INSERT INTO computed_metrics
                    (id, activity_id, metric_id, value, value_json,
                     category, computed_at, provenance)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (id) DO UPDATE SET
                    value       = EXCLUDED.value,
                    value_json  = EXCLUDED.value_json,
                    computed_at = EXCLUDED.computed_at,
                    provenance  = EXCLUDED.provenance
                """,
                rows,
            )
            logger.debug(f"Wrote {len(rows)} rows to computed_metrics")
        except Exception as db_error:
            raise StorageError(
                f"Failed to write computed_metrics: {db_error}"
            ) from db_error


# ── Helpers ───────────────────────────────────────────────────────────────────


def _safe_float(value: Any) -> float | None:
    """Convert a value to float, returning None for null/NaN/inf."""
    if value is None:
        return None
    try:
        f = float(value)
        import math

        return None if not math.isfinite(f) else f
    except (TypeError, ValueError):
        return None
