"""
HR–pace coupling and cardiac drift computation for GarminLens.

Operates on the enriched lengths Polars DataFrame (the same DataFrame that
_compute_session_metrics receives). Both functions return None when fewer than
MIN_HR_POINTS non-null HR values are present — the MetricEngine stores NULL
in computed_metrics and the metrics are silently omitted from API responses.

See docs/ANALYTICS.md §advanced-analytics.
"""

from __future__ import annotations

import polars as pl

# Minimum number of active lengths with HR data before computing.
# Below this threshold, results are statistically unreliable.
MIN_HR_POINTS = 5


def compute_hr_pace_coupling(df: pl.DataFrame, _config=None) -> float | None:
    """
    Pearson r between pace_per_100m and hr_avg_bpm across active lengths.

    Interpretation:
        r ≈ +1.0  →  HR rises with slower pace (expected aerobic response)
        r ≈  0.0  →  HR decoupled from pace (abnormal — possible drift artifact)
        r ≈ -1.0  →  HR falls with slower pace (unlikely — check data quality)

    Args:
        df: Enriched lengths DataFrame (must contain hr_avg_bpm and pace_per_100m).

    Returns:
        Pearson r in [-1.0, 1.0], or None if insufficient HR data.
    """
    if "hr_avg_bpm" not in df.columns or "pace_per_100m" not in df.columns:
        return None

    active = df.filter(pl.col("is_active")).select(
        ["hr_avg_bpm", "pace_per_100m"]
    ).drop_nulls()

    if len(active) < MIN_HR_POINTS:
        return None

    hrs   = active["hr_avg_bpm"].to_list()
    paces = active["pace_per_100m"].to_list()

    return _pearson_r(paces, hrs)


def compute_hr_drift_rate(df: pl.DataFrame, _config=None) -> float | None:
    """
    OLS slope of hr_avg_bpm vs ordinal length position (bpm per length).

    Positive = cardiac drift (HR rising over time at constant pace).
    Negative = HR settling (unusual — possible warm-up artifact).

    Args:
        df: Enriched lengths DataFrame (must contain hr_avg_bpm).

    Returns:
        Drift slope in bpm/length, or None if insufficient HR data.
    """
    if "hr_avg_bpm" not in df.columns:
        return None

    active = (
        df.filter(pl.col("is_active"))
        .with_row_index("_pos")
        .select(["_pos", "hr_avg_bpm"])
        .drop_nulls()
    )

    if len(active) < MIN_HR_POINTS:
        return None

    positions = active["_pos"].to_list()
    hrs       = active["hr_avg_bpm"].to_list()

    return _ols_slope(positions, hrs)


# ── Pure-Python statistics helpers ────────────────────────────────────────────


def _pearson_r(xs: list[float], ys: list[float]) -> float | None:
    """Pearson correlation coefficient — pure stdlib, no scipy."""
    n = len(xs)
    if n < 2:
        return None
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    cov    = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    std_x  = sum((x - mean_x) ** 2 for x in xs) ** 0.5
    std_y  = sum((y - mean_y) ** 2 for y in ys) ** 0.5
    if std_x == 0.0 or std_y == 0.0:
        return None
    return round(cov / (std_x * std_y), 4)


def _ols_slope(xs: list[float], ys: list[float]) -> float | None:
    """Ordinary least-squares slope — pure stdlib, no scipy."""
    n = len(xs)
    if n < 2:
        return None
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    ss_xx  = sum((x - mean_x) ** 2 for x in xs)
    ss_xy  = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    if ss_xx == 0.0:
        return None
    return round(ss_xy / ss_xx, 4)
