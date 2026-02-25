# METRICS.md

## Purpose

All metrics are **100% defined in `config/metrics/swim.yaml`** (and future sport files).  
Core engine discovers and computes them automatically.

## Metric Categories

- **Length-level** (per-length fact)
- **Set-level** (after reconstruction)
- **Session-level** (rollups)

## Core Swim Metrics (all config-driven)

**Per-length**
- Pace (s/100m or s/25y)
- Strokes per length
- Stroke rate (cadence)
- DPS (distance per stroke)
- SWOLF (classic + variants)
- Rest time (if rest length)
- HR avg (if present)

**Per-set**
- Avg pace, median SWOLF, stroke mix %
- Rest stats (median, tail, creep)
- Compliance score vs target (from experiment or coaching)

**Per-session**
- Total distance, duration
- Stroke mix % distance/time
- Flow metrics: continuous-swim block length, stoppage rate
- HR metrics: time-in-zone, recovery, drift
- Consistency indices (variance of pace/strokes at same effort)
- PR flags (best 25/50/100 equivalent, best SWOLF at pace band)

**Advanced (in config)**
- Efficiency frontier score
- Rolling 7/14/28d trends
- Bayesian trend with uncertainty

## Metric Declaration Format (example from config)

```yaml
metrics:
  swolf:
    display_name: "SWOLF"
    unit: "score"
    category: "length"
    source_fields: ["time_seconds", "stroke_count", "distance_m"]
    formula: "distance_m / (time_seconds / 60) + stroke_count"
    higher_is_better: false
    cacheable: true
    frontier_x: true
```

## Computation Engine

- Polars expressions (or registered UDFs for complex cases)
- Materialized in `computed_metrics` table
- Incremental: only recompute changed activities

## Related Documents

- `docs/CONFIGURATION.md`
- `docs/DATA_FLOW.md`
- `docs/RECONSTRUCTION.md` (set-level metrics depend on this)

Last updated: 2026-02-20  
Version: 1.0