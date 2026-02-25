# ARCHITECTURE.md

## Vision

GarminLens is a **local-first, config-driven intelligence platform** that turns raw Garmin FIT files and export ZIPs into actionable athletic insight.  

It starts with swimming (length-level truth, set reconstruction, SWOLF frontiers, structural coaching) and is deliberately engineered to support **any fitness activity** (run, bike, strength, etc.) by editing `config/` only — never by touching core code.

The architecture is deliberately layered, deterministic, and “explainable by design.” Every derived number can trace its provenance back to raw FIT fields through config-defined transforms.

## High-Level Architecture Diagram

```mermaid
flowchart TD
    A[User\nDrag-drop / Watched folder / Email] 
    --> B[Ingestion Pipeline\nZIP/FIT → Parser (fitparse + DuckDB FIT ext)]
    
    B --> C[Raw Vault\nFIT blobs + parsed JSON]
    B --> D[Canonical Storage\nDuckDB\n(versioned schema)]
    
    D --> E[Metric Engine\nConfig-driven Polars transforms\n(metrics/*.yaml)]
    E --> F[Reconstruction Engine\nSet/interval heuristics\n(heuristics/set_reconstruction.yaml)]
    
    F --> G[Analytics & Coaching\nTrends, PRs, experiments, levers\n(config-driven)]
    G --> H[Local FastAPI\nJSON API + CLI]
    
    H --> I[Frontend\nNext.js 15 + shadcn + Recharts + TanStack Table]
    
    style I fill:#1f2937,stroke:#3b82f6
```

**Key invariants**
- All domain logic lives in `config/` (see CONFIGURATION.md)
- Core (`src/backend/` and `src/frontend/`) is 100% generic
- Storage is local-first and fully offline
- Every computation is deterministic and cacheable

## Core Layers (strict separation)

| Layer                  | Location                     | Responsibility                              | Must be generic? | Config-driven? |
|------------------------|------------------------------|---------------------------------------------|------------------|----------------|
| Ingestion              | `src/backend/ingest/`        | Parse, dedupe, normalize units, store raw   | Yes              | Partially      |
| Storage                | DuckDB (`data/*.db`)         | Versioned schema, raw vault, computed views | Yes              | No             |
| Metric Computation     | `src/backend/metrics/`       | All pace, SWOLF, DPS, HR drift, etc.        | Yes              | **100%**       |
| Reconstruction         | `src/backend/reconstruct/`   | Set labeling, repeat blocks, flow metrics   | Yes              | **100%**       |
| Analytics & Coaching   | `src/backend/analytics/`     | Trends, experiments, advice, notifications  | Yes              | **100%**       |
| API / CLI              | `src/backend/api/`           | Endpoints + CLI commands                    | Yes              | No             |
| Frontend               | `src/frontend/`              | All UI, charts, interaction                 | Yes              | **100%** (tokens/labels) |

## Best-in-Class Recommendations (what we will actually ship)

### 1. The “3-lens” Home Dashboard (highest signal density)
- **Left**: Weekly experiment rows (Karpathy-style) with today highlight + progress
- **Center**: Trend lens (4 KPIs with sparklines + 2 distribution plots)
- **Right**: Advice lens (Primary lever + grading rubric + evidence links)

### 2. Right-side Detail Drawer (prevents mystery metrics)
- Triggered from anywhere (activity list, chart point, table row)
- Contains: set chips → lengths table → raw + derived fields with provenance tooltips

### 3. Two Signature Visuals (instant differentiation)
- **Per-length timeline**: pace + strokes/length + rest markers + optional HR overlay
- **Efficiency frontier scatter**: pace vs strokes/length with best points highlighted

### 4. Advice UX: Constraints + Autograde (structural, not vibes)
- Every recommendation compiles to Garmin-gradeable constraints (stroke cap, rest cap, continuous block length, pace band)
- Always includes evidence cards linking to exact triggering lengths/sets

### 5. Compare Mode as first-class citizen (Git-style)
- Persistent toggle
- Diff view: distributions, set structure deltas, “what broke first” attribution

### 6. Visual System Rules (expensive look & feel)
- Dense dark instrument-panel theme
- Stroke-type color tokens from `config/ui/tokens.yaml`
- 8pt grid, tight vertical rhythm
- Thin chart axes, median + IQR ribbons, no junk
- Keyboard-first + command palette (⌘K)

## Minimum Beautiful v1 (target after first major sprint)

Implement exactly these six things and you will already have a legitimately world-class personal tool:

1. Weekly rows dashboard with “today” callout
2. Per-length timeline with rest markers
3. Efficiency frontier scatter
4. Right-side drawer with set chips + lengths table + provenance
5. Advice panel with constraint + autograde + evidence links
6. Command palette (⌘K) + persistent compare mode

## Extensibility Principles

- Adding a new activity type = add entry to `config/activities.yaml` + new `metrics/*.yaml` + optional heuristics
- Adding a new metric = one entry in the appropriate metrics YAML (core engine auto-discovers)
- Adding a new UI chart = frontend reads config tokens/labels automatically
- No core code changes required for new sports or new advice levers

## Cross-cutting Concerns

- **Units**: Everything stored in SI (meters, seconds). UI conversion via `config/units.yaml`
- **Caching**: Materialized views in DuckDB, invalidated automatically on re-ingest
- **Provenance**: Every computed field carries a transformation chain for tooltips
- **Privacy**: Fully offline; optional encrypted DB file
- **Performance**: Targets listed in TECHNICAL_STANDARDS.md

## Related Documents (read in this order after this file)

- `docs/DATA_MODEL.md` — exact table schemas and Pydantic models
- `docs/DATA_FLOW.md` — detailed end-to-end sequence
- `docs/CONFIGURATION.md` — where every tunable lives
- `docs/VISUALIZATIONS.md` — full UI/UX spec

---

**This architecture is the blueprint.**  
Every implementation plan must explicitly map back to these layers and invariants.

Last updated: 2026-02-20  
Version: 1.0