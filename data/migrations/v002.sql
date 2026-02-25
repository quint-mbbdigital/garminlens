-- Migration v002: Swim-specific tables + computed metrics cache
-- Creates: lengths_swim, sets_swim, computed_metrics
--
-- See docs/DATA_MODEL.md §2,4,5 for full column documentation.
-- lengths_swim is per-length fact table for swimming activities.
-- sets_swim is populated by the reconstruction engine (docs/RECONSTRUCTION.md).
-- computed_metrics is the cache table refreshed by the metric engine.
--
-- Additive-only migrations — never DROP or RENAME columns.

-- ── Per-length fact table for swimming ───────────────────────────────────────
-- stroke_type values come from config/ui/tokens.yaml (never hard-coded here).
-- All derived metric columns (pace, swolf, dps_m) are computed by the metric
-- engine from config/metrics/swim.yaml formulas — never computed in SQL.
CREATE TABLE IF NOT EXISTS lengths_swim (
    length_id               TEXT    PRIMARY KEY,  -- {activity_id}_{length_number}
    activity_id             TEXT    NOT NULL,      -- References activities.activity_id
    length_number           INTEGER NOT NULL,      -- 1-based within activity
    is_active               BOOLEAN NOT NULL DEFAULT TRUE,
    stroke_type             TEXT,                  -- From config/ui/tokens.yaml
    distance_m              FLOAT,                 -- Pool length in meters (SI)
    time_seconds            FLOAT,                 -- Duration of this length
    stroke_count            INTEGER,               -- Detected strokes
    -- Derived metrics (computed by MetricEngine, stored here for fast reads)
    pace_seconds_per_100m   FLOAT,
    swolf                   FLOAT,
    dps_m                   FLOAT,                 -- Distance per stroke (meters)
    hr_avg_bpm              FLOAT,
    cadence                 FLOAT,                 -- Strokes per minute
    -- Audit columns
    raw_fields              JSON,                  -- All original FIT fields
    provenance              JSON,                  -- Transform chain for derived cols
    -- Unit constraints
    CHECK (distance_m IS NULL OR distance_m >= 0),
    CHECK (time_seconds IS NULL OR time_seconds >= 0),
    CHECK (stroke_count IS NULL OR stroke_count >= 0)
);

CREATE INDEX IF NOT EXISTS idx_lengths_swim_activity_id
    ON lengths_swim (activity_id);

CREATE INDEX IF NOT EXISTS idx_lengths_swim_length_number
    ON lengths_swim (length_number);

CREATE INDEX IF NOT EXISTS idx_lengths_swim_is_active
    ON lengths_swim (is_active);

CREATE INDEX IF NOT EXISTS idx_lengths_swim_stroke_type
    ON lengths_swim (stroke_type);

-- ── Reconstructed sets table for swimming ────────────────────────────────────
-- Populated by ReconstructionEngine after every ingest.
-- Label values (warmup, main, drill, sprint, cooldown) come from
-- config/heuristics/set_reconstruction.yaml — never hard-coded here.
CREATE TABLE IF NOT EXISTS sets_swim (
    set_id              TEXT    PRIMARY KEY,  -- {activity_id}_{set_number}
    activity_id         TEXT    NOT NULL,     -- References activities.activity_id
    set_number          INTEGER NOT NULL,     -- 1-based within activity
    label               TEXT    NOT NULL,     -- Config-driven label
    length_count        INTEGER NOT NULL,
    total_distance_m    FLOAT   NOT NULL,
    total_time_seconds  FLOAT   NOT NULL,
    rest_seconds        FLOAT   NOT NULL DEFAULT 0.0,
    avg_pace            FLOAT,               -- Seconds per 100m
    avg_swolf           FLOAT,               -- Median SWOLF for set
    stroke_mix          JSON,                -- % distance by stroke type
    CHECK (length_count >= 0),
    CHECK (total_distance_m >= 0),
    CHECK (total_time_seconds >= 0),
    CHECK (rest_seconds >= 0)
);

CREATE INDEX IF NOT EXISTS idx_sets_swim_activity_id
    ON sets_swim (activity_id);

-- ── Computed metrics cache ────────────────────────────────────────────────────
-- One row per (activity_id, metric_id).
-- metric_id values are defined in config/metrics/*.yaml — never hard-coded here.
-- value_json holds complex values (stroke_mix dict, etc.); value holds scalars.
CREATE TABLE IF NOT EXISTS computed_metrics (
    id          TEXT      PRIMARY KEY,   -- {activity_id}_{metric_id}
    activity_id TEXT      NOT NULL,      -- References activities.activity_id
    metric_id   TEXT      NOT NULL,      -- From config/metrics/*.yaml
    value       DOUBLE,                  -- Scalar computed value
    value_json  JSON,                    -- Non-scalar values (dicts, lists)
    category    TEXT      NOT NULL,      -- 'session', 'set', or 'length'
    computed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    provenance  JSON,                    -- Source fields + transform chain
    UNIQUE (activity_id, metric_id)
);

CREATE INDEX IF NOT EXISTS idx_computed_metrics_activity_id
    ON computed_metrics (activity_id);

CREATE INDEX IF NOT EXISTS idx_computed_metrics_metric_id
    ON computed_metrics (metric_id);

-- ── Record this migration ─────────────────────────────────────────────────────
INSERT INTO schema_version (version, description)
VALUES (2, 'Swim tables: lengths_swim, sets_swim, computed_metrics')
ON CONFLICT (version) DO NOTHING;
