# TECHNICAL_STANDARDS.md

## Quality Bar — Staff-Engineer Level

This document is the **non-negotiable quality standard** for every line of code, configuration, and documentation in GarminLens.  
Claude (and any human contributor) must follow it exactly. Violations are not permitted.

### 1. Core Philosophy (repeat from CLAUDE.md)
- **Config is king** — zero domain logic in `src/`
- **Core is generic** — reusable across any sport/activity without code changes
- **Local-first & private** — no external services, no telemetry
- **Deterministic & reproducible** — same input FIT/ZIP → identical derived metrics every time
- **Readable first** — optimize for future-you reading the code 6 months from now
- **Explicit over implicit** — no magic, no hidden side-effects

### 2. General Code Standards
- All new files must include a top-level module docstring explaining purpose and key references (e.g., “See docs/DATA_MODEL.md and config/metrics.yaml”).
- Variable and function names must be **long and descriptive** (e.g., `normalize_pool_length_to_meters`, not `norm_len`).
- No abbreviations unless they are industry-standard (FIT, HR, DPS, SWOLF).
- Maximum line length: 100 characters (Python) / 120 characters (TypeScript).
- Functions ≤ 40 lines unless it is a pure data transformation pipeline.
- No commented-out code. Use `# TODO:` or Git history instead.

### 3. Python Backend Standards
- Python 3.12+
- **Formatting & Linting**: Black + Ruff (strict mode). Run on every save.
- **Type Safety**: Full type hints everywhere. Use `typing` + Pydantic v2 models for all data structures.
- **Async**: Use `asyncio` + `httpx`/`aiofiles` for all I/O (ingest, API, file watching). Synchronous code only for CPU-bound pure functions.
- **Dependencies**: Pin exact versions in `requirements.txt`. No loose `>=`.
- **Data Processing**: Prefer Polars over pandas for speed and lazy evaluation. DuckDB for all persistent storage and complex queries.
- **Error Handling**:
  - Never use bare `except:`.
  - Custom exceptions in `src/backend/exceptions.py`.
  - Every public function must document possible exceptions in its docstring.
  - Graceful degradation: log at ERROR level and continue where possible.
- **Logging**: Loguru only. Structured JSON logs in production mode. Every major step (ingest start, dedupe, metric computation, etc.) gets an INFO or DEBUG entry with context.

### 4. Frontend (Next.js + TypeScript) Standards
- TypeScript `strict: true`.
- Use shadcn/ui + Radix primitives exclusively for components (no raw Tailwind div soup).
- All components are server-components by default unless interactivity is required.
- Data fetching: React Server Components + local FastAPI calls (no client-side fetches where possible).
- State management: Zustand or URL params only (no Redux).
- Charts: Recharts with consistent theme (dark, minimal axes, median + IQR ribbons). All charts must handle empty/null data gracefully — render a descriptive `EmptyState` component rather than a blank canvas.
- Tables: Use plain `<table>` for simple display tables (faster render, no initialization freeze on state change). Use TanStack Table v8 only when multi-column sort, filtering, pinning, or column-visibility toggles are genuinely required. The LengthsTable is the canonical example of a plain-table pattern.
- Colors: Never hard-code hex values in component files. All colors must reference CSS custom properties (`hsl(var(--accent))`, `hsl(var(--success))`, `hsl(var(--error))`, etc.) or flow in from config-driven token props. Hard-coded hex is only permitted inside `config/ui/tokens.yaml`.
- Accessibility: ARIA labels on all interactive elements. Keyboard navigation first-class (⌘K palette, J/K arrows, etc.).
- Performance: No unnecessary re-renders. Use `React.memo` and `useMemo` judiciously. Lazy-load heavy dashboards.

### 5. Configuration & Domain Logic
- All YAML files in `config/` must be fully commented and versioned (`config_version: 1` at top).
- Every configurable value used in code must be loaded via a typed Pydantic settings model (`ConfigModel`).
- No defaults in code — every default lives in `config/defaults.yaml` and can be overridden.

### 6. Data & Schema Standards
- DuckDB schema versioned in `data/migrations/`.
- All derived metrics must be **100% deterministic** and recomputable from raw FIT fields only.
- Raw FIT blobs stored in `data/raw_vault/` with activity_id as filename.
- Computed cache tables invalidated automatically on re-ingest (via `last_modified` timestamp).
- Unit handling: everything stored internally in SI/canonical units (meters, seconds, bpm). UI converts on display only.

### 7. Testing & Verification
- **No TDD required** — velocity is more important than 100% unit test coverage.
- Integration tests (in `tests/integration/`) for:
  - End-to-end ingest → metrics pipeline
  - Schema migrations
  - Determinism checks (same FIT twice → identical output)
- UI changes verified manually in dev mode.
- Every new feature must include at least one example in `docs/EXAMPLE_RUN.md` after implementation.

### 8. Performance & Scalability
- Target: < 2 seconds to ingest a 200-length swim on a 2020 MacBook.
- Target: < 300 ms to load any dashboard with 2 years of data.
- Use lazy loading, pagination, and DuckDB indexes aggressively.
- Profile any new metric computation > 100 ms.

### 9. Git & Versioning
- Conventional commits: `feat:`, `fix:`, `docs:`, `chore:`, `refactor:`.
- Main branch always deployable (frontend builds, backend CLI works).
- Every PR must update relevant docs/ if behavior changes.

### 10. Documentation Standards
- All major modules have a corresponding `docs/*.md`.
- Code comments only for “why”, never “what”.
- Every public API endpoint and CLI command documented in `docs/`.

### Enforcement
When planning or implementing anything, Claude must:
1. Explicitly state “Compliance with TECHNICAL_STANDARDS.md verified” in every plan.
2. Reference the specific section(s) being followed.
3. Flag any potential violation immediately and propose a compliant alternative.

These standards exist to keep the codebase clean, extensible, and a joy to work with for years.

Last updated: 2026-02-25
Version: 1.1