-- Migration v001: Core tables
-- Creates: schema_version, activities, hr_samples, raw_vault_index
--
-- See docs/DATA_MODEL.md §1,3 for full column documentation.
-- All timestamps stored in UTC. All distances in meters (SI canonical).
-- Additive-only migrations — never DROP or RENAME columns.

-- ── Schema version tracking ──────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS schema_version (
    version     INTEGER     PRIMARY KEY,
    applied_at  TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    description TEXT        NOT NULL
);

-- ── Activities (session-level, all sport types) ───────────────────────────────
-- activity_type values come from config/activities.yaml (never hard-coded here).
CREATE TABLE IF NOT EXISTS activities (
    activity_id      TEXT        PRIMARY KEY,
    activity_type    TEXT        NOT NULL,
    start_ts         TIMESTAMP   NOT NULL,
    end_ts           TIMESTAMP,
    duration_seconds INTEGER,
    distance_m       FLOAT,
    device_id        TEXT,
    raw_fit_hash     TEXT        NOT NULL,
    ingested_at      TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    schema_version   INTEGER     NOT NULL DEFAULT 1,
    metadata         JSON,
    -- Unit constraints: stored values must be non-negative
    CHECK (distance_m IS NULL OR distance_m >= 0),
    CHECK (duration_seconds IS NULL OR duration_seconds >= 0)
);

-- Unique constraint: same file hash should only appear once per activity
CREATE UNIQUE INDEX IF NOT EXISTS idx_activities_hash
    ON activities (raw_fit_hash);

CREATE INDEX IF NOT EXISTS idx_activities_type
    ON activities (activity_type);

CREATE INDEX IF NOT EXISTS idx_activities_start_ts
    ON activities (start_ts);

-- ── Heart-rate samples (per-second, shared across activity types) ─────────────
CREATE TABLE IF NOT EXISTS hr_samples (
    sample_id     TEXT        PRIMARY KEY,   -- {activity_id}_{timestamp_epoch_ms}
    activity_id   TEXT        NOT NULL,      -- References activities.activity_id
    timestamp     TIMESTAMP   NOT NULL,
    hr_bpm        INTEGER     NOT NULL,
    position_lat  FLOAT,                     -- Optional: open-water GPS
    position_lon  FLOAT,
    CHECK (hr_bpm > 0 AND hr_bpm < 300)
);

CREATE INDEX IF NOT EXISTS idx_hr_samples_activity_id
    ON hr_samples (activity_id);

CREATE INDEX IF NOT EXISTS idx_hr_samples_timestamp
    ON hr_samples (timestamp);

-- ── Raw vault index (tracks filesystem location of original .fit blobs) ───────
CREATE TABLE IF NOT EXISTS raw_vault_index (
    activity_id      TEXT    PRIMARY KEY,    -- References activities.activity_id
    file_path        TEXT    NOT NULL,       -- Absolute path to .fit in raw_vault/
    file_size_bytes  BIGINT,
    raw_fit_hash     TEXT    NOT NULL,
    stored_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ── Record this migration ─────────────────────────────────────────────────────
INSERT INTO schema_version (version, description)
VALUES (1, 'Core tables: activities, hr_samples, raw_vault_index')
ON CONFLICT (version) DO NOTHING;
