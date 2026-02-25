# INGESTION.md

## Purpose

This document defines the complete **data ingestion & sync pipeline** for GarminLens.  
All ingestion is idempotent, deduplicated, and fully config-driven for any activity type.

**Core invariants** (enforced by CLAUDE.md):
- Never hard-code Garmin-specific fields — everything routes through `config/activities.yaml` and `config/pool.yaml`.
- Raw FIT files are preserved forever in the vault.
- Re-ingest of the same file is a no-op (or upsert with metadata refresh).

## Supported Import Methods

1. **Drag & drop** — Garmin Connect export ZIP bundles (contains multiple FIT + summary XML)
2. **Direct FIT** — single `.fit` file or batch folder drag/drop
3. **Watched folder** — monitor `~/Downloads` (or any config-defined path) and auto-ingest on file creation/modification
4. **Email-to-ingest** — forward Garmin export email to a local mailbox (IMAP watcher optional)
5. **CLI** — `garminlens ingest path/to/file.zip --activity-type swim`
6. **API** — POST to `/ingest` (local FastAPI, multipart file or base64)

## Ingestion Pipeline (step-by-step)

1. **File detection & validation**
   - Accept `.zip`, `.fit`
   - Validate magic bytes / FIT header via `fitparse` or DuckDB FIT extension

2. **Extraction**
   - ZIP → extract all `.fit` files
   - Single FIT → direct

3. **Parsing**
   - Use DuckDB FIT extension (preferred) or `fitparse` fallback
   - Extract all messages: `file_id`, `session`, `length`, `lap`, `record` (HR, etc.)
   - Capture device metadata (manufacturer, product, firmware)

4. **Deduplication**
   - Compute `raw_fit_hash = sha256(file_bytes)`
   - Check `activities.raw_fit_hash`
   - If exists → skip or upsert timestamps/metadata only

5. **Normalization & canonicalization** (see QUALITY_AND_NORMALIZATION.md)
   - Auto-detect pool units (yards vs meters) from `config/pool.yaml`
   - Normalize everything to SI units (meters, seconds)
   - Pool-length inference with confidence score
   - Timezone alignment to UTC + local calendar bucketing

6. **Storage**
   - Insert into `activities`, `lengths_swim`, `hr_samples`, etc. (see DATA_MODEL.md)
   - Copy original FIT to `data/raw_vault/{activity_id}.fit`
   - Trigger metric engine + reconstruction engine

7. **Post-ingest hooks**
   - Invalidate computed cache for this activity
   - Run quality checks
   - Emit structured Loguru event
   - Optional: trigger post-swim summary notification

## Incremental & Re-ingest Behavior

- Idempotent upserts on `activity_id` + `start_ts`
- Schema migrations applied automatically (see DATA_MODEL.md)
- Multi-device support: capture device_id/firmware changes in metadata
- “Near-real-time” mode: filesystem watcher (watchdog) or IMAP idle

## Configuration Points (all in config/)

- `config/activities.yaml` → supported types + primary tables
- `config/pool.yaml` → yard/meter detection rules, common lengths (25y, 25m, 50m, SCM…)
- `main.yaml` → watched_folder_path, email_ingest settings

## Error Handling & Resilience

- Corrupt FIT → log ERROR, move to `data/quarantine/`, continue with other files
- Partial ZIP → ingest valid FITs, report skipped files
- Duplicate start_ts but different hash → flag as “possible overlapping session” (see QUALITY)

## CLI Examples

```bash
garminlens ingest ~/Downloads/garmin_export.zip
garminlens ingest --watch ~/Downloads
garminlens reingest ACTIVITY_ID
```

## Related Documents

- `docs/DATA_FLOW.md` — full end-to-end sequence
- `docs/DATA_MODEL.md` — exact tables populated
- `docs/QUALITY_AND_NORMALIZATION.md` — validation & unit rules
- `docs/CONFIGURATION.md` — where all tunable ingest rules live

Last updated: 2026-02-20  
Version: 1.0