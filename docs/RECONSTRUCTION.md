# RECONSTRUCTION.md

## Purpose

The “what did I actually do?” engine that turns raw lengths into meaningful sets, intervals, and workout structure.

## Set/Interval Reconstruction Heuristics (all in config/heuristics/set_reconstruction.yaml)

- Explicit rest lengths (device-flagged)
- Time gaps > threshold (default 15 s, configurable)
- Pace or stroke-type change thresholds
- Minimum lengths per set (default 2)

## Labeling Logic (config-driven)

- Warmup / cooldown: low pace + high rest
- Main set: sustained pace, repeat blocks
- Drills: stroke mix or explicit drill flag
- Sprints: high pace, short distance

## Repeat-Block Detection

- Detect “8×25” even with variable rests
- Rep-level compliance scoring (pace target, stroke cap, rest cap)

## Wall Behavior & Flow Metrics

- Micro-rests, long breaks, push-off patterns
- Continuous-swim block length
- Stoppage rate
- Rest creep within session

## Output

- Populates `sets_swim` table (see DATA_MODEL.md)
- Generates structured workout card for UI
- Feeds directly into coaching advice and experiment scoring

## Configuration Example

```yaml
set_reconstruction:
  max_rest_gap_seconds: 15
  pace_change_threshold_pct: 8
  stroke_change_counts_as_new_set: true
  minimum_lengths_per_set: 2
  labeling_rules:
    warmup: {max_pace: "2:00/100m", min_rest_ratio: 0.4}
```

## Related Documents

- `docs/METRICS.md` (set-level metrics)
- `docs/COACHING.md` (uses reconstructed sets for advice)
- `docs/VISUALIZATIONS.md` (set chips in drawer)

Last updated: 2026-02-20  
Version: 1.0