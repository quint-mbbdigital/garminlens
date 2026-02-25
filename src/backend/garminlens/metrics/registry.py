"""
Metric registry for GarminLens.

Holds all metric definitions loaded from config/metrics/*.yaml and provides
a lookup interface for the MetricEngine. Also registers built-in Python UDFs
for complex metrics whose formula cannot be expressed as a single Polars Expr
(those declared with formula: "custom:function_name").

Adding a new custom UDF:
1. Declare the metric in config/metrics/*.yaml with formula: "custom:my_udf_v1"
2. Write the function here following the UDFFunction signature
3. Register it in _register_builtin_udfs()

See docs/METRICS.md, docs/CONFIGURATION.md#metrics (custom UDFs section).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable

import polars as pl
from loguru import logger

from garminlens.config.models import ConfigModel, MetricConfig

if TYPE_CHECKING:
    pass

# Type alias: UDF receives the full lengths DataFrame + config, returns a scalar or dict.
UDFFunction = Callable[[pl.DataFrame, ConfigModel], Any]


class MetricRegistry:
    """
    Catalogue of all metric definitions and custom UDF functions.

    Instantiate once with the loaded ConfigModel. MetricEngine uses this
    to iterate over metrics by category and look up UDF implementations.

    Usage:
        registry = MetricRegistry(config)
        for metric_id, metric in registry.metrics_by_category("session"):
            ...
        udf_fn = registry.get_udf("rest_creep_v1")
    """

    def __init__(self, config: ConfigModel) -> None:
        """
        Args:
            config: Fully loaded ConfigModel. Metric definitions come from
                    config.metrics (merged from config/metrics/*.yaml).
        """
        self._config = config
        self._metrics: dict[str, MetricConfig] = config.metrics
        self._udfs: dict[str, UDFFunction] = {}
        self._register_builtin_udfs()
        logger.debug(
            f"MetricRegistry initialised: {len(self._metrics)} metrics, "
            f"{len(self._udfs)} UDFs"
        )

    def get_metric(self, metric_id: str) -> MetricConfig | None:
        """Return a MetricConfig by ID, or None if not found."""
        return self._metrics.get(metric_id)

    def metrics_by_category(
        self, category: str
    ) -> list[tuple[str, MetricConfig]]:
        """
        Return all metrics matching the given category, sorted by metric_id.

        Args:
            category: One of "length", "set", or "session".

        Returns:
            List of (metric_id, MetricConfig) tuples.
        """
        return sorted(
            [
                (mid, mc)
                for mid, mc in self._metrics.items()
                if mc.category == category
            ],
            key=lambda item: item[0],
        )

    def register_udf(self, udf_name: str, fn: UDFFunction) -> None:
        """
        Register a custom Python UDF for metrics with formula: "custom:{udf_name}".

        Args:
            udf_name: Name as it appears after "custom:" in the formula string.
            fn: Python callable with signature (df: pl.DataFrame, config: ConfigModel) -> Any.
        """
        self._udfs[udf_name] = fn
        logger.debug(f"Registered custom metric UDF: {udf_name}")

    def get_udf(self, udf_name: str) -> UDFFunction | None:
        """Return a registered UDF by name, or None."""
        return self._udfs.get(udf_name)

    # ── Built-in UDF registration ──────────────────────────────────────────────

    def _register_builtin_udfs(self) -> None:
        """Register all built-in Python UDFs for complex metrics."""
        self.register_udf("rest_creep_v1", _compute_rest_creep_v1)
        self.register_udf("stroke_mix_v1", _compute_stroke_mix_v1)
        self.register_udf("consistency_score_v1", _compute_consistency_score_v1)
        self.register_udf("hr_pace_coupling_v1", _compute_hr_pace_coupling_v1)
        self.register_udf("hr_drift_rate_v1", _compute_hr_drift_rate_v1)


# ── Built-in UDF implementations ──────────────────────────────────────────────
# All functions receive the enriched lengths DataFrame (with computed length-level
# metrics already added as columns) and the full ConfigModel.


def _compute_rest_creep_v1(df: pl.DataFrame, config: ConfigModel) -> float:
    """
    Compute rest creep: how much average rest time grows across the session.

    Rest creep = avg(rest_time in second half) − avg(rest_time in first half).
    Positive = rests are getting longer (fatigue or declining focus).

    Returns 0.0 if there are fewer than 4 rest lengths.

    See docs/COACHING.md (rest_creep lever).
    """
    rest_df = df.filter(pl.col("is_active").not_()).select(
        pl.col("time_seconds").alias("rest")
    )

    if rest_df.is_empty() or len(rest_df) < 4:
        return 0.0

    n = len(rest_df)
    mid = n // 2
    first_half_avg = float(rest_df.head(mid)["rest"].mean() or 0.0)
    second_half_avg = float(rest_df.tail(n - mid)["rest"].mean() or 0.0)
    return round(max(0.0, second_half_avg - first_half_avg), 2)


def _compute_stroke_mix_v1(df: pl.DataFrame, config: ConfigModel) -> dict[str, float]:
    """
    Compute percentage of active distance by stroke type.

    Returns a dict keyed by stroke type token (from config/ui/tokens.yaml):
        {"freestyle": 80.5, "breaststroke": 19.5}

    Stroke type keys that are None are bucketed as "unknown".
    """
    active_df = df.filter(pl.col("is_active"))
    if active_df.is_empty():
        return {}

    total_distance = float(active_df["distance_m"].sum() or 0.0)
    if total_distance == 0:
        return {}

    # Group by stroke_type → sum of distance
    stroke_totals = (
        active_df.with_columns(
            pl.col("stroke_type").fill_null("unknown").alias("stroke_type")
        )
        .group_by("stroke_type")
        .agg(pl.col("distance_m").sum().alias("dist"))
        .sort("stroke_type")
    )

    return {
        str(row["stroke_type"]): round(float(row["dist"]) / total_distance * 100.0, 1)
        for row in stroke_totals.iter_rows(named=True)
    }


def _compute_consistency_score_v1(df: pl.DataFrame, config: ConfigModel) -> float:
    """
    Compute a 0–100 consistency score for the session.

    Score = 100 − weighted coefficient-of-variation across pace, stroke count,
    and rest time. Higher = more consistent swimming.

    Weights come from config/analytics.yaml#consistency.
    """
    active_df = df.filter(pl.col("is_active"))
    if len(active_df) < 4:
        return 0.0

    weights = config.analytics.consistency

    def coefficient_of_variation(series: pl.Series) -> float:
        clean = series.drop_nulls()
        if len(clean) < 2:
            return 0.0
        mean = float(clean.mean() or 0.0)
        if mean == 0:
            return 0.0
        return float(clean.std() or 0.0) / mean

    pace_cv = coefficient_of_variation(active_df["pace_per_100m"]) if "pace_per_100m" in active_df.columns else 0.0
    stroke_cv = coefficient_of_variation(active_df["stroke_count"].cast(pl.Float64)) if "stroke_count" in active_df.columns else 0.0

    rest_df = df.filter(pl.col("is_active").not_())
    rest_cv = coefficient_of_variation(rest_df["time_seconds"]) if not rest_df.is_empty() else 0.0

    weighted_cv = (
        weights.pace_variance_weight * pace_cv
        + weights.stroke_count_variance_weight * stroke_cv
        + weights.rest_time_variance_weight * rest_cv
    )

    # Map CV to 0–100: CV of 0 = 100 (perfect), CV >= max_cv_threshold = 0.
    max_cv = config.analytics.consistency.max_cv_threshold
    score = max(0.0, min(100.0, 100.0 * (1.0 - weighted_cv / max_cv)))
    return round(score, 1)


def _compute_hr_pace_coupling_v1(df: pl.DataFrame, config: ConfigModel) -> float | None:
    """Wrapper for HR–pace Pearson r computation. See analytics/hr_analysis.py."""
    from garminlens.analytics.hr_analysis import compute_hr_pace_coupling
    return compute_hr_pace_coupling(df, config)


def _compute_hr_drift_rate_v1(df: pl.DataFrame, config: ConfigModel) -> float | None:
    """Wrapper for cardiac drift OLS slope. See analytics/hr_analysis.py."""
    from garminlens.analytics.hr_analysis import compute_hr_drift_rate
    return compute_hr_drift_rate(df, config)
