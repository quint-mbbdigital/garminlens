-- Migration v003: Cycling activity support
-- No new per-activity tables needed (bike uses GPS record messages, not length messages).
-- This migration documents the addition of cycling support and is additive-only.
--
-- Bike activities are stored in the shared `activities` table (activity_type = 'bike').
-- Metrics are defined in config/metrics/bike.yaml and computed by MetricEngine.
-- The activities table already supports bike activities — no schema changes required.
--
-- See docs/OPTIONAL_FEATURES_PLAN.md §Phase O9.

-- Record this migration
INSERT INTO schema_version (version, description)
VALUES (3, 'Cycling support: bike activity_type enabled (no new tables required)')
ON CONFLICT (version) DO NOTHING;
