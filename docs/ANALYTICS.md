# ANALYTICS.md

## Purpose

This document defines all **trend, consistency, progression, and advanced analytics** in GarminLens.  
Everything is config-driven via `config/metrics/*.yaml` and rolling-window definitions in `config/analytics.yaml`.

**Core principle**: All analytics are recomputable from canonical storage (see DATA_MODEL.md) and remain deterministic.

## Rolling Trends (7d / 14d / 28d)

- Pace, strokes/length, SWOLF, DPS, rest metrics
- Computed as materialized views or on-the-fly Polars queries
- Sparklines + delta indicators everywhere in UI

## Consistency Indices (config-defined)

- Pace variance at same stroke type / pace band
- Stroke-count variance at similar pace
- Rest-time distribution tail (rest creep)
- Stroke-mix stability
- “Messiness score” (weighted combination of variances)

## Progression Curves

- Efficiency frontier (pace vs strokes/length) with Pareto-optimal points
- Effort curve (pace vs HR, when HR present)
- Change-point detection (Bayesian or simple CUSUM, configurable)
- Personalized fatigue indicator (rest creep + stroke variance)

## PR Tracking

- Speed PRs: best 25/50/100 equivalent (normalized by pool length)
- Efficiency PRs: best SWOLF at sustainable pace band
- Freshness/consistency streaks (days since last swim, weekly frequency)

## Advanced Analytics (optional depth, all config-toggled)

- Bayesian trend estimation with uncertainty bands (small-sample friendly)
- Efficiency frontier modeling (Pareto front)
- HR–pace coupling + drift decomposition
- Swim “style embedding” for clustering sessions (optional scikit-learn or Polars-native)

## Configuration Points

- `config/analytics.yaml` — window sizes, variance thresholds, frontier axes, Bayesian priors
- Metrics in `config/metrics/swim.yaml` declare `trendable: true`, `frontier_x: true`, etc.

## Related Documents

- `docs/METRICS.md` — base metrics
- `docs/RECONSTRUCTION.md` — set-level inputs
- `docs/EXPERIMENTS_AND_COMPARISON.md` — experiment scoring uses these

Last updated: 2026-02-20  
Version: 1.0