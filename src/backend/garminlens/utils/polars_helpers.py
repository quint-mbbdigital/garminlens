"""
Shared Polars utility functions for GarminLens.

These helpers are used by the MetricEngine (Phase 4) and ReconstructionEngine (Phase 4)
to build reliable, readable Polars expressions.

All functions are pure — no side effects, no I/O, fully deterministic.
See docs/TECHNICAL_STANDARDS.md §3 (Polars preference over pandas).
See docs/METRICS.md §computation-engine.
"""

from __future__ import annotations

import polars as pl

from garminlens.exceptions import MetricComputationError


# ── Expression builders ───────────────────────────────────────────────────────


def safe_divide(
    numerator_col: str | pl.Expr,
    denominator_col: str | pl.Expr,
    fill_value: float = 0.0,
) -> pl.Expr:
    """
    Divide two Polars columns, replacing division-by-zero with fill_value.

    Used throughout the metric engine to avoid NaN propagation in derived metrics
    (e.g. DPS = distance_m / stroke_count — stroke_count can be 0).

    Args:
        numerator_col: Column name string or Polars Expr for the numerator.
        denominator_col: Column name string or Polars Expr for the denominator.
        fill_value: Value to substitute when denominator is 0 or null.

    Returns:
        Polars Expr that evaluates to numerator / denominator (or fill_value).

    Example:
        dps_expr = safe_divide("distance_m", "stroke_count", fill_value=0.0)
    """
    numerator_expr = (
        pl.col(numerator_col) if isinstance(numerator_col, str) else numerator_col
    )
    denominator_expr = (
        pl.col(denominator_col)
        if isinstance(denominator_col, str)
        else denominator_col
    )

    return (
        pl.when(denominator_expr.is_null() | (denominator_expr == 0))
        .then(pl.lit(fill_value))
        .otherwise(numerator_expr / denominator_expr)
    )


def active_lengths_only(df_or_expr: pl.LazyFrame | pl.Expr) -> pl.Expr:
    """
    Build a filter expression that selects only active (swimming) lengths.

    Args:
        df_or_expr: Unused — returns a standalone boolean filter expression.

    Returns:
        Polars Expr that is True for active lengths (is_active == True).
    """
    return pl.col("is_active").eq(True)


def compute_pace_expr(
    time_col: str = "time_seconds",
    distance_col: str = "distance_m",
    target_distance: float = 100.0,
) -> pl.Expr:
    """
    Build a Polars expression for pace in seconds per target_distance meters.

    Args:
        time_col: Name of the column holding time in seconds.
        distance_col: Name of the column holding distance in meters.
        target_distance: Target reference distance (100.0 for /100m, 91.44 for /100y).

    Returns:
        Polars Expr: (time / distance) * target_distance.
    """
    return safe_divide(time_col, distance_col, fill_value=float("nan")) * target_distance


# ── Validation helpers ────────────────────────────────────────────────────────


def require_columns(df: pl.DataFrame | pl.LazyFrame, required: list[str]) -> None:
    """
    Assert that a DataFrame has all required columns, raising MetricComputationError if not.

    Called at the start of any engine method that depends on specific columns existing.

    Args:
        df: Polars DataFrame or LazyFrame to check.
        required: List of column names that must be present.

    Raises:
        MetricComputationError: If any required column is missing.
    """
    if isinstance(df, pl.LazyFrame):
        available = df.columns
    else:
        available = df.columns

    missing = [col for col in required if col not in available]
    if missing:
        raise MetricComputationError(
            f"Required column(s) missing from DataFrame: {missing}. "
            f"Available columns: {available}. "
            f"Check that the ingestion pipeline populates these FIT fields."
        )


# ── Statistical helpers ───────────────────────────────────────────────────────


def compute_iqr_bounds(
    series: pl.Series,
    multiplier: float,
) -> tuple[float, float]:
    """
    Compute the IQR-based outlier bounds for a Polars Series.

    Bounds: (Q1 - multiplier * IQR, Q3 + multiplier * IQR).
    Used by the QualityChecker and ConsistencyIndexer for outlier detection.

    Args:
        series: Polars Series of numeric values (nulls are dropped before computation).
        multiplier: IQR multiplier. 1.5 = standard box-plot; 2.5 = lenient.
                    Source from config/analytics.yaml#consistency.iqr_multiplier.

    Returns:
        Tuple of (lower_bound, upper_bound) floats.
        Returns (-inf, +inf) if the series has fewer than 4 non-null values.
    """
    clean = series.drop_nulls()
    if len(clean) < 4:
        return (float("-inf"), float("inf"))

    q1 = clean.quantile(0.25, interpolation="nearest")
    q3 = clean.quantile(0.75, interpolation="nearest")

    if q1 is None or q3 is None:
        return (float("-inf"), float("inf"))

    iqr = q3 - q1
    lower_bound = q1 - multiplier * iqr
    upper_bound = q3 + multiplier * iqr
    return (lower_bound, upper_bound)


def rolling_mean_expr(
    col: str,
    window_size: int,
    min_periods: int = 1,
) -> pl.Expr:
    """
    Build a Polars rolling mean expression.

    Args:
        col: Column name to apply the rolling mean to.
        window_size: Number of rows in the rolling window.
        min_periods: Minimum number of non-null values required to compute the mean.

    Returns:
        Polars Expr for the rolling mean.
    """
    return pl.col(col).rolling_mean(window_size=window_size, min_periods=min_periods)


def percent_change_expr(col: str) -> pl.Expr:
    """
    Build a Polars expression for the period-over-period percent change.

    Args:
        col: Column name to compute percent change over.

    Returns:
        Polars Expr: (current - previous) / previous * 100.
    """
    previous = pl.col(col).shift(1)
    current = pl.col(col)
    return safe_divide(current - previous, previous, fill_value=0.0) * 100.0


# ── LazyFrame utilities ───────────────────────────────────────────────────────


def collect_or_raise(lazy_frame: pl.LazyFrame, context: str) -> pl.DataFrame:
    """
    Collect a Polars LazyFrame, wrapping any error in MetricComputationError.

    Args:
        lazy_frame: The LazyFrame to collect.
        context: Human-readable description of what is being computed (for error messages).

    Returns:
        Collected pl.DataFrame.

    Raises:
        MetricComputationError: If Polars raises during collect().
    """
    try:
        return lazy_frame.collect()
    except Exception as polars_error:
        raise MetricComputationError(
            f"Polars computation failed while {context}: {polars_error}"
        ) from polars_error
