# QUALITY_AND_NORMALIZATION.md

## Purpose

All data entering the system is normalized to canonical units and subjected to rigorous quality gates.  
Goal: zero “garbage in” while remaining fully offline and config-driven.

## Normalization Rules (all config-driven)

- **Units**: Everything stored in SI (meters, seconds, bpm). Conversions defined in `config/units.yaml` and `config/pool.yaml`.
- **Pool detection**: Auto-infer 25y / 25m / 50m / SCM / SCY from distance + device metadata + common Garmin quirks.
- **Timezone**: All timestamps stored in UTC. Calendar bucketing uses local timezone from device metadata or user config.
- **Multi-device**: Normalize across watch changes/firmware via device_id mapping in config.

## Quality Checks & Assertions (run after every ingest)

**Hard failures** (reject or quarantine):
- Impossible values (negative distance, pace < 20 s/100m or > 300 s/100m, etc.)

**Soft flags** (stored in `activities.metadata.quality_flags`):
- Yard↔meter conversion sanity checks
- Pool-length inference confidence < 80 %
- Duplicate/overlapping sessions (same start_ts, different hash)
- Outlier detection (pace, stroke count, cadence spikes) using IQR or config thresholds
- Stroke-type consistency (mixed-stroke lengths without drill flag)
- Rest-vs-active misclassification (common Garmin quirks)
- HR drift anomalies (if HR present)
- Rest creep within session
- Timezone/day alignment mismatches

## Provenance & Explainability

Every length and metric stores full transform chain (see DATA_FLOW.md).  
Hover tooltip in UI shows: “SWOLF = distance_m / (time/60) + strokes | config/metrics/swim.yaml:42”

## Bug-Proofing Features

- Idempotent re-ingest with full recompute
- Schema migration safety (additive only)
- Raw FIT vault for forensic re-parsing
- Live quality dashboard: the `AdviceLens` right panel shows a collapsible “Data quality” section
  with per-flag counts, severity-colored indicator dots (high/medium/low), and the activity IDs
  affected. Sourced from `GET /analytics/quality`.

## Configuration Points

- `config/heuristics/quality_checks.yaml` — hard-failure thresholds and soft-flag IQR multipliers
- `config/quality_flags.yaml` — maps flag names to severity levels (high/medium/low) for UI coloring.
  Unknown flags default to `”medium”`. Add entries here to control how flags appear in AdviceLens.
- `config/pool.yaml` — inference heuristics and known Garmin quirks per device

## Related Documents

- `docs/INGESTION.md`
- `docs/DATA_MODEL.md`
- `docs/DATA_FLOW.md`

Last updated: 2026-02-25
Version: 1.1
