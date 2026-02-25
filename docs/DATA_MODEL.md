# DATA_MODEL.md

## Purpose

This document defines the **canonical, versioned, local-first data model** for GarminLens.

All raw and derived data lives in a single DuckDB database (`data/garminlens.db`).  
The model is deliberately **activity-type aware** but **core-generic**: new sports (run, bike, etc.) add new tables or columns via config only — never by changing schema code.

**Key design principles** (enforced by TECHNICAL_STANDARDS.md and CONFIGURATION.md):
- Everything stored in SI/canonical units (meters, seconds, bpm, etc.)
- Raw FIT data preserved forever for audit & re-computation
- All derived metrics are **100% deterministic** and recomputable from raw fields
- Schema is versioned with zero-downtime migrations
- High-performance queries on lengths (hundreds per activity) and hr_samples (thousands per activity)

## Storage Architecture

```
data/
├── garminlens.db                  # Main DuckDB file (all tables + views)
├── raw_vault/                     # Filesystem folder (one .fit per activity)
└── migrations/                    # SQL migration scripts (v001.sql, v002.sql…)
```

- **DuckDB** chosen for:
  - Native FIT extension (direct `.fit` ingest)
  - Columnar performance on analytical queries
  - Materialized views
  - Single-file portability + optional encryption
- **Raw vault** stores original binary FIT files (immutable)

## Core Tables

### 1. `activities` (session-level — common to all sports)

| Column                  | Type          | Description                                      | Indexed? | Notes |
|-------------------------|---------------|--------------------------------------------------|----------|-------|
| `activity_id`           | TEXT PRIMARY KEY | Garmin activity UUID or hash                    | Yes      | Unique across all time |
| `activity_type`         | TEXT          | From config/activities.yaml ("swim", "run", …)  | Yes      | |
| `start_ts`              | TIMESTAMP     | UTC start time                                   | Yes      | |
| `end_ts`                | TIMESTAMP     | UTC end time                                     | No       | |
| `duration_seconds`      | INTEGER       | Total elapsed                                    | No       | |
| `distance_m`            | FLOAT         | Total distance (canonical meters)                | No       | |
| `device_id`             | TEXT          | Watch serial / firmware info                     | No       | |
| `raw_fit_hash`          | TEXT          | SHA-256 of original FIT for dedupe               | Yes      | |
| `ingested_at`           | TIMESTAMP     | When this record was created/updated             | No       | |
| `schema_version`        | INTEGER       | Data model version at ingest                     | No       | |
| `metadata`              | JSON          | Any extra Garmin fields (pool_length, etc.)      | No       | |

### 2. `lengths_{activity_type}` (e.g. `lengths_swim`) — per-length fact table

Created dynamically per enabled activity that supports lengths (see `config/activities.yaml`).

| Column                  | Type      | Description                                      | Indexed? |
|-------------------------|-----------|--------------------------------------------------|----------|
| `length_id`             | TEXT PK   | `{activity_id}_{length_number}`                  | Yes      |
| `activity_id`           | TEXT FK   | References activities.activity_id                | Yes      |
| `length_number`         | INTEGER   | 1-based within activity                          | Yes      |
| `is_active`             | BOOLEAN   | True = swimming, False = rest/push-off           | Yes      |
| `stroke_type`           | TEXT      | From config/ui/tokens.yaml ("freestyle", …)      | Yes      |
| `distance_m`            | FLOAT     | Usually pool length (25.0, 50.0, …)              | No       |
| `time_seconds`          | FLOAT     | Duration of this length                          | No       |
| `stroke_count`          | INTEGER   | Detected strokes                                 | No       |
| `pace_seconds_per_100m` | FLOAT     | Derived (config-driven)                          | No       |
| `swolf`                 | FLOAT     | Derived (config-driven)                          | No       |
| `dps_m`                 | FLOAT     | Distance per stroke                              | No       |
| `hr_avg_bpm`            | FLOAT     | If HR present                                    | No       |
| `cadence`               | FLOAT     | Strokes/min where available                      | No       |
| `raw_fields`            | JSON      | All original FIT fields for this length          | No       |
| `provenance`            | JSON      | Transformation chain (for tooltips)              | No       |

### 3. `hr_samples` (per-second heart-rate, shared across activities)

| Column            | Type      | Description                     | Indexed? |
|-------------------|-----------|---------------------------------|----------|
| `sample_id`       | TEXT PK   | `{activity_id}_{timestamp}`     | Yes      |
| `activity_id`     | TEXT FK   | References activities           | Yes      |
| `timestamp`       | TIMESTAMP | UTC                             | Yes      |
| `hr_bpm`          | INTEGER   | Heart rate                      | No       |
| `position_lat`    | FLOAT     | Optional (open water)           | No       |
| `position_lon`    | FLOAT     | Optional                        | No       |

### 4. `sets_{activity_type}` (derived — e.g. `sets_swim`)

Materialized after reconstruction engine runs.

| Column                  | Type    | Description                                      |
|-------------------------|---------|--------------------------------------------------|
| `set_id`                | TEXT PK | `{activity_id}_{set_number}`                     |
| `activity_id`           | TEXT FK |                                                  |
| `set_number`            | INTEGER | 1-based                                          |
| `label`                 | TEXT    | "warmup", "main", "drill", "sprint", … (config-driven heuristics) |
| `length_count`          | INTEGER | Number of lengths in set                         |
| `total_distance_m`      | FLOAT   |                                                  |
| `total_time_seconds`    | FLOAT   |                                                  |
| `rest_seconds`          | FLOAT   | Time to next set                                 |
| `avg_pace`              | FLOAT   |                                                  |
| `avg_swolf`             | FLOAT   |                                                  |
| `stroke_mix`            | JSON    | % distance by stroke type                        |

### 5. `computed_metrics` (cache table — one row per activity + metric)

Materialized view refreshed on re-ingest. Columns generated dynamically from `config/metrics/*.yaml`.

Example columns for swim:
- `activity_id`
- `metric_id` (e.g. "swolf_median", "rest_creep_seconds", "efficiency_frontier_score")
- `value`
- `category` (session / set / length)
- `computed_at`

### 6. `raw_vault` (filesystem + registry table)

- Filesystem: `data/raw_vault/{activity_id}.fit`
- Registry table `raw_vault_index` tracks location + hash

## Pydantic Models (used by API & CLI)

Located in `src/backend/models/`

- `ActivityModel` (base + discriminated union by activity_type)
- `LengthModel` (generic + swim-specific fields)
- `SetModel`
- `MetricValueModel`
- `IngestResultModel`

All models are generated/validated against the config at startup for perfect sync.

## Schema Versioning & Migrations

- `schema_version` column on every table
- Migration scripts in `data/migrations/vXXX.sql`
- On startup: `Migrator` class checks current version and applies missing scripts atomically
- Backward-compatible only (add columns/tables, never remove)

## Computed Cache Invalidation

Any re-ingest of an activity:
1. Deletes all rows in `computed_metrics`, `sets_*`, derived views for that `activity_id`
2. Re-runs metric engine + reconstruction engine
3. Re-materializes views

## Extensibility for New Activities

To add “run”:
1. Add `"run"` to `config/activities.yaml`
2. Create `lengths_run` table (or skip if activity has no lengths)
3. Core ingestion detects activity_type and routes to correct tables automatically
4. All metrics from `config/metrics/run.yaml` appear in `computed_metrics`

No code changes required.

## Data Integrity Guarantees

- Foreign keys enforced
- Check constraints for units (distance_m >= 0, etc.)
- Unique constraint on `(activity_id, raw_fit_hash)`
- All timestamps stored in UTC
- Pool length inference stored in `activities.metadata` with confidence score

## Related Documents

- `docs/INGESTION.md` — how data flows into these tables
- `docs/QUALITY_AND_NORMALIZATION.md` — validation rules applied on ingest
- `docs/METRICS.md` — which fields are computed from which raw FIT records
- `docs/CONFIGURATION.md` — how table names and metric columns are driven by config

---

**This is the single source of truth for the database.**  
Every implementation plan involving data must reference this document and the exact table/column names.

Last updated: 2026-02-20  
Version: 1.0