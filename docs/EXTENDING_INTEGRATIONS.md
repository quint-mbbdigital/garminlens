# EXTENDING_INTEGRATIONS.md

## Purpose

How to extend the system and all integration/export paths.

## Adding New Activities / Sports

1. Add to `config/activities.yaml`
2. Create `config/metrics/{new}.yaml`
3. (Optional) Add heuristics
4. Update `main.yaml` enabled list
→ Core remains untouched.

## Integrations & Export

- CSV / Parquet
- Notion / Obsidian daily note snippet
- Markdown workout cards
- Calendar events (planned swims)
- Shareable static HTML/PDF reports
- Optional future Garmin API (manual export preferred)

## Agent / Automation Ergonomics

- Local FastAPI JSON API (read-only + ingest)
- Rich CLI: `ingest`, `validate`, `summarize`, `diff`, `generate-workout`
- Natural-language query layer (future local LLM tool calls)
- “Explain” mode returns exact rows + provenance

## Privacy, Security & Reliability

- Fully offline by default
- Optional encrypted DuckDB
- Redaction controls for shared reports
- Reproducible builds
- Automated backups (single encrypted archive)
- Comprehensive logging + data-health dashboard

## Configuration Points

- `main.yaml` for export paths, API settings
- `config/privacy.yaml` for redaction rules

## Future-Proofing

- Official Garmin partner API path (high friction)
- Multi-sport config expansion
- Mobile PWA
- Local AI agent

## Related Documents

- `docs/CONFIGURATION.md`
- `docs/INGESTION.md` (email/watch extensions)
- `docs/ARCHITECTURE.md` (extensibility principles)

Last updated: 2026-02-20  
Version: 1.0