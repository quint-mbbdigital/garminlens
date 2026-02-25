GarminLens — Gap Remediation Plan

> **Status as of 2026-02-25: All phases R0–R6 + Impeccable.style Rounds 1–3 are COMPLETE.**
> See "Forward-Looking Gap Analysis" at the bottom for remaining work.

---

## Original Context

After a full audit (16 docs, all config YAMLs, 62 backend Python files, 15+ frontend TSX files),
there were substantive gaps between the intended design and the current implementation. The system
was built in two passes (Sonnet 1M backend, default Sonnet UI), causing drift. Everything below
was either (a) fully designed in docs but absent from code, or (b) partially wired in store/API
but never connected to UI.

---

## Phases (All Complete ✓)

### Phase 0 — Pre-flight ✓
- DB integrity check: deleted 1 bad activity (Feb 10 erroneous session), verified idempotency
- README.md rewritten to reflect current state
- This plan saved to docs/REMEDIATION_PLAN.md

### Phase 1 — Wire Existing Store State ✓
- Unit system toggle (⌘U button + ⌘U keyboard shortcut), threaded through all 6 components
- Time-window control (7d/14d/28d segmented control in TrendLens)
- Keyboard shortcuts: ⌘U, D, J, K, Enter
- Compare toggle button

### Phase 2 — LengthTimeline Enhancements ✓
- HR overlay (red line on LengthTimeline when HR data available)
- Set boundary markers (vertical dashed lines per set)
- Brush/zoom control at chart bottom

### Phase 3 — Missing Analytics Visualizations ✓
- DistributionChart component (Pace/Strokes/Rest histograms)
- Distributions tab in ActivityDetail
- Consistency score bar (config-driven thresholds from defaults.yaml)
- Provenance tooltips (Radix Tooltip on SWOLF/Pace cells in LengthsTable)

### Phase 4 — Backend API Completeness ✓
- GET /config/metrics — metric catalog from config, fully config-driven
- GET /analytics/compare — session diff as JSON, config-driven
- GET /analytics/quality — aggregated quality flag report, metadata parsed in Python
- api.ts: getMetricCatalog, compareActivities, getQualityDashboard

### Phase 5 — Compare Mode UI ✓
- CompareLens component with A/B slot buttons in TrendLens
- Right panel swaps from AdviceLens to CompareLens when compare mode active

### Phase 6 — Drawer Mode ✓
- Sheet component (Radix Dialog + CSS keyframe animations)
- ActivityDrawer client component fetches 5 data calls in parallel
- TrendLens session rows call openDrawer(id) not router.push
- Full-page /dashboard/activity/[id] still works as deep-link fallback
- ActivityNav onNavigate prop for drawer-compatible navigation

---

## Cross-Cutting Concerns (Applied Throughout)

1. **Config is king** — Zero hardcoded colors, labels, metric IDs, or thresholds in src/
2. **TypeScript strict** — All props/types fully typed, no any
3. **Error boundaries** — Every async client fetch has try/catch with graceful error state
4. **Tooltip color system** — All Recharts contentStyle uses hsl(215 30% 28%) bg
5. **DuckDB fetchall() pattern** — No pyarrow dependency
6. **Keyboard guards** — All keydown handlers guard against INPUT/TEXTAREA focus

---

## Forward-Looking Gap Analysis
*Audited 2026-02-24 against live code after all R0–R6 phases complete.*

### 1. Run Metrics (COMPLETE as of 2026-02-24)
**What was done:**
- Created `config/metrics/run.yaml` with 3 session metrics: `run_pace_per_km`,
  `run_duration_seconds`, `run_avg_hr_bpm`
- Added `MetricEngine._compute_for_activity_row()` path for `supports_lengths=False` activities
- Added source field checking to `_compute_session_metrics` so swim metrics are silently
  skipped for run activities (and vice versa)
- Fixed `common.yaml` `duration_seconds` source_fields to accurately reflect `time_seconds`
  (the actual formula dependency)
- Common `distance_m` metric computes for runs automatically (activities row has `distance_m`)

**To activate:** Restart backend + run `garminlens recompute --all`

### 2. Quality Dashboard UI (COMPLETE as of 2026-02-24)
**What was done:**
- `page.tsx`: added `api.getQualityDashboard(activityType)` to server-side parallel fetch
- `ThreeLensDashboard.tsx`: added `quality?: QualityDashboardResponse` prop
- `AdviceLens.tsx`: added collapsible "Data quality" panel at bottom showing flag counts
  and per-flag breakdown (sorted by count, from API)

### 3. CommandPalette Search (COMPLETE as of 2026-02-24)
**What was done:**
- Removed `.slice(0, 14)` limit — all activities are now searchable
- Improved `value` prop to include activity type, date, distance, duration for
  comprehensive fuzzy filtering (cmdk handles filtering via the `value` prop)
- Fixed hardcoded "swim" label → uses `a.activityType` dynamically

### 4. REMEDIATION_PLAN.md Updated (this file)

---

---

## Impeccable.style Round 3 (2026-02-25) — COMPLETE ✓

### Phase 1 — Colorize
- `config/ui/tokens.yaml`: added `activityTypeTokens` section (swim 🏊 blue, run 🏃 green, bike 🚴 amber)
- `config/quality_flags.yaml`: NEW file — severity map for 8 known flag names (high/medium/low)
- Backend: `ActivityTypeToken` + `QualityFlagSeverityConfig` Pydantic models; `severity: str` field
  on `QualityFlagSummaryResponse`; `activity_type_tokens` on `UITokensResponse`
- 8 hardcoded hex fallbacks → CSS custom properties across `TrendLens`, `ActivityDetail`,
  `EfficiencyFrontier`, `LengthTimeline`, `SetChips`, `SparkLine`
- `AdviceLens`: severity-colored dot (`bg-error/warning/text-muted`) + matching text color per flag row

### Phase 2 — Empty States
- NEW `src/components/ui/empty-state.tsx` — shared `EmptyState` component (icon, title, description, action)
- Applied to: `ExperimentRows` (no weeks / no PRs), `EfficiencyFrontier` (no pace data),
  `LengthTimeline` (all-rest guard), `SparkLine` (returns stable-height `<div>` when all values null)

### Phase 3 — Chart Depth
- `EfficiencyFrontier`: x/y domain clamped when single-value (±2 strokes / ±10s pace) to prevent
  axis collapse; `EmptyState` when `active.length === 0`
- `LengthTimeline`: HR axis `padding={{ top: 10 }}` to prevent peak clipping; all-rest empty state
- `SparkLine`: returns `<div style={{ height }} />` (not `null`) when all values null — preserves
  KPI card height to prevent layout shift on data load

### Phase 4 — UX Critique
- `CommandPalette`: 6-shortcut footer grid (↑↓ · ↵ · Esc · J/K · D · ⌘U); removed confusing
  "Keyboard shortcuts" nav item (now redundant with footer); activity type icon next to each result
- `TrendLens`: J/K/↵ navigation hint paragraph below session list (hidden in compare mode)
- `ActivityDetail`: `CoachingCard` sub-component — secondary lever + collapsible all-levers
  score bars (matches AdviceLens parity)
- `ThreeLensDashboard`: streak bar right side shows `{timeWindowDays}d window` indicator
  alongside "Last session" date

---

## Remaining Gaps (post-2026-02-25 audit)

### Metrics Catalog UI (LOW — still open)
`GET /config/metrics` and `api.getMetricCatalog()` exist but nothing renders the catalog in the UI.
**Suggested:** Add a "Metrics" group inside `CommandPalette` showing metric_id, display_name,
unit, and category. Static read — no additional API needed.
**Files:** `src/frontend/src/components/CommandPalette.tsx`

---

## Optional / Future Work (Not MVP)

| Category | Feature | Doc |
|----------|---------|-----|
| Ingestion | Email/IMAP auto-ingest | INGESTION.md |
| Analytics | Bayesian trend estimation with uncertainty bands | ANALYTICS.md |
| Analytics | HR–pace coupling & drift decomposition | ANALYTICS.md |
| Analytics | Swim style embedding / session clustering | ANALYTICS.md |
| Coaching | Workout auto-generation from distributions | COACHING.md |
| Coaching | Periodization templates (8-week block, deload) | COACHING.md |
| Coaching | Session builder with tech/aero/speed sliders | COACHING.md |
| Export | CSV/Parquet data export | EXTENDING_INTEGRATIONS.md |
| Export | Notion/Obsidian daily note snippet | EXTENDING_INTEGRATIONS.md |
| Export | Shareable HTML/PDF session report | EXTENDING_INTEGRATIONS.md |
| Export | Calendar event (.ical) export | EXTENDING_INTEGRATIONS.md |
| Security | Encrypted DuckDB (optional) | EXTENDING_INTEGRATIONS.md |
| Multi-sport | Cycling, strength metrics in config | EXTENDING_INTEGRATIONS.md |
| Integrations | Garmin partner API sync | EXTENDING_INTEGRATIONS.md |
| Platform | Mobile PWA | EXTENDING_INTEGRATIONS.md |
| Platform | Local LLM natural-language query layer | EXTENDING_INTEGRATIONS.md |
