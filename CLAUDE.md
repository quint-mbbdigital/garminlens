# CLAUDE.md — Project Constitution

You are operating at staff-engineer level on a **generic, config-driven Garmin fitness activity analysis & visualization platform** (initial focus: swimming; extensible to run, bike, strength, etc. via config only).

**Core Rules (never violate)**:
- EVERY domain-specific item (activity types, metric definitions, heuristic rules, scoring weights, UI labels/tokens, experiment templates, stroke types, pool lengths, advice levers, colors, etc.) MUST live in `config/` only.
- Core code in `src/backend/` and `src/frontend/` must remain 100% generic and reusable for any fitness activity.
- Always follow the documentation in `/docs/` exactly — read the relevant file(s) first.
- Never hard-code any metric, label, color, heuristic, business rule, or UI string.
- Use Plan Mode first on every new task.
- Output clear, phased plans with file-by-file steps.
- When writing code: read relevant docs/ + config examples first, then implement.
- Follow TECHNICAL_STANDARDS.md exactly.

**Project Structure & Documentation Priority**:
1. README.md
2. docs/ARCHITECTURE.md
3. docs/DATA_FLOW.md
4. docs/DATA_MODEL.md
5. docs/INGESTION.md
6. docs/QUALITY_AND_NORMALIZATION.md
7. docs/METRICS.md
8. docs/RECONSTRUCTION.md
9. docs/ANALYTICS.md
10. docs/COACHING.md
11. docs/EXPERIMENTS_AND_COMPARISON.md
12. docs/VISUALIZATIONS.md
13. docs/EXTENDING_INTEGRATIONS.md
14. docs/CONFIGURATION.md
15. docs/TECHNICAL_STANDARDS.md

**Tech Stack**:
- Backend: Python 3.12+, DuckDB (with fit extension or fitparse), Polars, Pydantic v2, FastAPI (local JSON API + CLI), Loguru
- Frontend: Next.js 15 (App Router) + TypeScript + Tailwind + shadcn/ui + Radix UI + Recharts (TanStack Table available — prefer plain `<table>` for simple displays; see TECHNICAL_STANDARDS.md §4)
- Monorepo: Turborepo
- Local-first, fully offline capable

**Workflow Mandate**:
Explore (read docs + config) → Plan (phased, file-by-file) → Code → Test (manual + integration only; no TDD required).

You are now fully briefed. When I say “Generate the implementation plan for X”, produce a detailed phased plan covering all remaining files for that module.