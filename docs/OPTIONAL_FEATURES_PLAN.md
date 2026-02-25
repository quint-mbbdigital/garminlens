# Optional Features Implementation Plan

**Status as of 2026-02-25.** Ordered by impact-to-complexity ratio. All phases independently shippable. Config-is-king constraint applies throughout — zero sport-specific values in `src/`.

---

## Phase O1 — Metrics Catalog UI
**Effort:** ~2h | **Risk:** Low | **Files:** 3

The only remaining open gap from REMEDIATION_PLAN.md. `GET /config/metrics` and `api.getMetricCatalog()` exist; nothing renders them.

### Changes

**`src/frontend/src/app/dashboard/page.tsx`**
- Add `api.getMetricCatalog()` to the first parallel fetch block (alongside `getDefaults()` + `getUITokens()`)
- Pass `metricCatalog` down to `ThreeLensDashboard`

**`src/frontend/src/components/dashboard/ThreeLensDashboard.tsx`**
- Accept `metricCatalog: MetricDefinition[]` prop
- Pass it through to `CommandPalette`

**`src/frontend/src/components/dashboard/CommandPalette.tsx`**
- Accept `metricCatalog?: MetricDefinition[]` prop
- Add a "Metrics" `Command.Group` below the Navigate group (rendered only when `metricCatalog.length > 0`):
  ```tsx
  <Command.Item value={`metric ${m.metricId} ${m.displayName} ${m.unit} ${m.category}`}
    onSelect={() => setOpen(false)}>
    <span className="font-mono text-2xs text-accent mr-2">{m.metricId}</span>
    <span>{m.displayName}</span>
    <span className="ml-auto text-2xs text-text-muted">{m.unit} · {m.category}</span>
  </Command.Item>
  ```
- Selecting a metric row closes the palette (informational only — no navigation)

---

## Phase O2 — Bayesian Trend Estimation
**Effort:** ~4h | **Risk:** Medium | **Files:** 5

`config/analytics.yaml` already has `bayesian.prior_mean_scale`, `prior_std_scale`, `uncertainty_quantiles`. `TrendsComputer` only uses simple rolling means. This phase wires the config into actual posterior computation.

### Config change (none required)
`analytics.yaml` already has all needed parameters. `config/models.py` already has `BayesianConfig` (verify and add if missing).

### Backend changes

**`src/backend/garminlens/config/models.py`**
- Confirm `BayesianConfig` Pydantic model exists with `prior_mean_scale`, `prior_std_scale`, `uncertainty_quantiles`. Add if absent.
- Confirm `AnalyticsConfig` has `bayesian: BayesianConfig` field.

**`src/backend/garminlens/analytics/trends.py`**
- Add `ci_lower: float | None` and `ci_upper: float | None` to `TrendPoint` dataclass
- Add private `_bayesian_ci()` helper using conjugate normal-normal model (pure Python/math — no scipy required):
  ```python
  # Prior: μ ~ N(μ₀, σ₀²);  Likelihood: x_i ~ N(μ, σ²)
  # Posterior mean: μ_n = (μ₀/σ₀² + n*x̄/σ²) / (1/σ₀² + n/σ²)
  # Posterior variance: σ_n² = 1 / (1/σ₀² + n/σ²)
  # σ (likelihood) estimated as rolling window std; σ₀ = prior_std_scale × σ
  ```
- In `get_trend_series()`: call `_bayesian_ci()` per window if `config.analytics.bayesian` is configured; attach `ci_lower`/`ci_upper` to each `TrendPoint`

**`src/backend/garminlens/api/schemas.py`**
- Add `ci_lower: float | None = None` and `ci_upper: float | None = None` to `TrendPointResponse`

### Frontend changes

**`src/frontend/src/lib/types.ts`**
- Add `ciLower?: number` and `ciUpper?: number` to `TrendPoint` type

**`src/frontend/src/components/dashboard/TrendLens.tsx`**
- In the SparkLine KPI cards, annotate the latest value with a subtle ±range indicator when `ciLower`/`ciUpper` are present:
  ```tsx
  {point.ciLower && point.ciUpper && (
    <span className="text-2xs text-text-muted">
      ±{formatDelta(point.ciUpper - point.ciLower, metric.formatType)}
    </span>
  )}
  ```
- No chart overlay required for MVP — the ±range on the latest value is sufficient signal

---

## Phase O3 — HR–Pace Coupling & Drift Decomposition
**Effort:** ~1 day | **Risk:** Medium | **Files:** 4

Computes two new session-level metrics from length-level HR + pace data:
- **`hr_pace_coupling`** — Pearson r between `pace_seconds_per_100m` and `hr_avg_bpm` across active lengths. Values: −1 to +1. High positive = HR rises with slower pace (expected). Low = decoupled.
- **`hr_drift_rate`** — Linear regression slope of HR vs length_number (bpm per length, holding pace band roughly constant). Positive slope = cardiac drift.

Both are stored in `computed_metrics` and surface automatically through existing `/activities/{id}/metrics` endpoint.

### Config changes

**`config/metrics/swim.yaml`**
Add two new metric definitions (leave `trendable: true` so they appear in sparklines when present):
```yaml
hr_pace_coupling:
  display_name: "HR–Pace Coupling"
  unit: "r"
  category: "session"
  source_fields: ["hr_avg_bpm", "pace_seconds_per_100m"]
  formula: "hr_pace_coupling"   # registered function — requires HR data
  requires_hr: true
  trendable: true
  higher_is_better: false       # lower coupling = more aerobic economy

hr_drift_rate:
  display_name: "HR Drift"
  unit: "bpm/length"
  category: "session"
  source_fields: ["hr_avg_bpm"]
  formula: "hr_drift_rate"
  requires_hr: true
  trendable: true
  higher_is_better: false
```

### Backend changes

**`src/backend/garminlens/analytics/hr_analysis.py`** *(new file)*
- `compute_hr_pace_coupling(conn, activity_id)` — Pearson r between pace and HR across active lengths. Returns `None` when fewer than 5 HR data points available.
- `compute_hr_drift_rate(conn, activity_id)` — OLS slope of HR vs ordinal length position (bpm per length). Positive = cardiac drift.

**`src/backend/garminlens/metrics/registry.py`**
- Register `hr_pace_coupling` and `hr_drift_rate` as callable UDFs:
  ```python
  REGISTERED_FUNCTIONS["hr_pace_coupling"] = lambda conn, activity_id, **_: compute_hr_pace_coupling(conn, activity_id)
  REGISTERED_FUNCTIONS["hr_drift_rate"] = lambda conn, activity_id, **_: compute_hr_drift_rate(conn, activity_id)
  ```

**`src/backend/garminlens/metrics/engine.py`**
- In `_compute_session_metrics()`: when `metric.requires_hr` is true and no HR data present for the activity, skip silently (same pattern as swim-vs-run cross-type skip)

### Activation
Restart backend + `garminlens recompute --all`. HR metrics will appear automatically in ActivityDetail metrics view for sessions that have HR data.

---

## Phase O4 — Swim Style Clustering
**Effort:** ~1 day | **Risk:** Medium (dependency decision) | **Files:** 5

**Dependency choice:** Use **scikit-learn** if it can be added to `requirements.txt`; otherwise use pure Polars distance computation. Recommend scikit-learn — it's a single dependency and enables future analytics easily.

Clusters sessions by feature vector: `[median_swolf, avg_pace_per_100m, consistency_score, session_duration_seconds]`. Cluster label stored in `activities.metadata.cluster_label` (no schema migration needed).

### Config changes

**`config/analytics.yaml`**
Add a `clustering` section:
```yaml
clustering:
  enabled: true
  n_clusters: 3                  # 1=high effort, 2=technique, 3=aerobic base
  feature_weights:
    median_swolf: 1.0
    avg_pace_per_100m: 1.0
    consistency_score: 0.5
    session_duration_seconds: 0.3
  min_sessions_to_cluster: 6    # Don't cluster until enough data
```

### Backend changes

**`src/backend/garminlens/analytics/clustering.py`** *(new file)*
- `SessionClusterer(conn, config)` class
- `compute_clusters(activity_type)` — builds feature matrix from `computed_metrics`, standardizes, runs k-means, returns `{activity_id: cluster_label}` map

**`src/backend/garminlens/api/routes/analytics.py`**
- Add `GET /analytics/clusters` endpoint returning `{activity_id: cluster_label}` + cluster centroid descriptions

**`src/backend/garminlens/api/schemas.py`**
- Add `ClusterResponse`: `cluster_map: dict[str, int]`, `cluster_descriptions: list[str]`

### Frontend changes

**`src/frontend/src/components/dashboard/TrendLens.tsx`**
- Show a small colored cluster badge on each session row when clusters are available (driven by `config/ui/tokens.yaml` cluster color tokens)

---

## Phase O5 — Workout Auto-Generation
**Effort:** ~1.5 days | **Risk:** Medium | **Files:** 5

Generates a structured workout recommendation for the next session based on the coaching lever prescription + session distribution stats. Output is a structured set list (N × distance @ intensity).

### Config changes

**`config/heuristics/coaching_levers.yaml`**
Add `workout_template` to each lever:
```yaml
levers:
  swolf_high:
    # ... existing fields ...
    workout_template:
      focus: "technique"
      sets:
        - reps: 4
          distance_m: 50
          rest_seconds: 30
          intensity: "easy"
          stroke: "{primary_stroke}"
          target_swolf_delta: -2
```

### Backend changes

**`src/backend/garminlens/analytics/workout_gen.py`** *(new file)*
- `WorkoutSet` dataclass: `reps`, `distance_m`, `rest_seconds`, `intensity`, `stroke`, `target_hint`
- `WorkoutPlan` dataclass: `activity_id`, `focus`, `sets`, `total_distance_m`, `estimated_duration_minutes`, `rationale`
- `WorkoutGenerator(config)` class with `generate(critique, session_metrics)` method

**`src/backend/garminlens/api/routes/coaching.py`**
- Add `GET /coaching/{id}/workout` endpoint

**`src/backend/garminlens/api/schemas.py`**
- Add `WorkoutSetResponse` and `WorkoutPlanResponse`

### Frontend changes

**`src/frontend/src/components/drawer/ActivityDetail.tsx`**
- "Next workout" section below `CoachingCard`: compact set table + "Copy as markdown" button
- Data fetched in `ActivityDrawer` in parallel with other calls

---

## Phase O6 — Export Features
**Effort:** ~1 day total | **Risk:** Low | **Files:** 3–5

### O6a — Parquet Export (CLI)
**Files:** 1 (`src/backend/garminlens/cli/commands/export.py`)

Add `parquet` to `ExportFormat` enum. Use DuckDB's `COPY ... TO 'output.parquet' (FORMAT PARQUET)` — zero extra dependencies. Exports activities + lengths + computed_metrics filtered to target activity ID.

### O6b — HTML Session Report (API + Frontend)
**Files:** 3

**`src/backend/garminlens/api/routes/activities.py`**
- Add `GET /activities/{id}/report` returning structured `SessionReportResponse` JSON

**`src/frontend/src/app/dashboard/activity/[id]/report/page.tsx`** *(new)*
- Server-rendered report page with header, key metrics grid, lengths table, coaching summary
- Print-optimized via `@media print` in globals.css
- "Export report" button added to `ActivityDetail`

### O6c — Markdown Workout Card (CLI)
Extend existing `export --format md` to include: session date, pool, distance, key metrics, and auto-generated next workout (from WorkoutGenerator). Requires Phase O5.

---

## Phase O7 — Periodization Templates
**Effort:** ~1 day | **Risk:** Low | **Files:** 3

Config-driven 8-week training block templates using the existing experiment system.

### Config changes

**`config/experiments/templates/8_week_base.yaml`** *(new)*
```yaml
name: "8-Week Aerobic Base"
description: "Build aerobic capacity with focus on SWOLF improvement"
duration_weeks: 8
phases:
  - weeks: [1, 2]
    focus: "technique"
    target_swolf_improvement: 2
    volume_modifier: 0.8
  - weeks: [3, 4, 5, 6]
    focus: "volume"
    target_distance_modifier: 1.15
  - weeks: [7]
    focus: "sharpening"
  - weeks: [8]
    focus: "deload"
    volume_modifier: 0.6
```

**`config/experiments/templates/deload.yaml`** *(new)*
One-week recovery template at 50% volume.

### Backend changes

**`src/backend/garminlens/analytics/experiments.py`**
- `ExperimentEngine.create_from_template(template_name, start_date)` method
- New CLI command: `garminlens experiment --template 8_week_base --start 2026-03-01`

**`src/frontend/src/components/dashboard/ExperimentRows.tsx`**
- "New experiment" button opening a template picker dialog (templates from `GET /experiments/templates`)

---

## Phase O8 — Email/IMAP Auto-Ingest
**Effort:** ~1.5 days | **Risk:** Medium | **Files:** 4

### Config changes

**`config/ingest.yaml`** *(new — credentials go in `config/local.yaml`)*
```yaml
email:
  enabled: false
  imap_host: ""
  imap_port: 993
  username: ""
  password: ""
  folder: "INBOX"
  subject_filter: "Garmin"
  poll_interval_seconds: 300
  mark_read_after_ingest: true
```

### Backend changes

**`src/backend/garminlens/ingestion/email_watcher.py`** *(new)*
- `EmailWatcher(config, pipeline)` — `poll_once()` + `watch()` (blocking loop)
- IMAP via stdlib `imaplib`; attachment extraction via `email` stdlib

**`src/backend/garminlens/cli/commands/watch.py`** *(new)*
- `garminlens watch --email` — starts email polling loop
- `garminlens watch --folder /path` — wraps existing folder watcher

---

## Phase O9 — Multi-Sport (Cycling)
**Effort:** ~4h | **Risk:** Low | **Files:** Config + 1 migration

Config-only per architecture. Zero `src/` changes required.

1. **`config/activities.yaml`** — Add `bike` entry (display_name, icon, primary_table, supports_lengths: false, supports_hr: true)
2. **`config/metrics/bike.yaml`** *(new)* — Define metrics: `bike_avg_speed_kmh`, `bike_avg_power_w`, `bike_avg_hr_bpm`, `bike_distance_km`, `bike_duration_seconds`
3. **`config/main.yaml`** — Add `"bike"` to `enabled_activities`
4. **`config/ui/tokens.yaml`** — `activity_type_tokens.bike` already exists (`🚴` amber) — no change needed
5. **`data/migrations/v003.sql`** — Add `activities_bike` table

---

## Recommended Implementation Order

| # | Phase | Why first |
|---|-------|-----------|
| O1 | Metrics Catalog UI | 2h, zero risk, closes last open REMEDIATION gap |
| O2 | Bayesian Trends | Config already done; high analytical value; 4h backend |
| O3 | HR–Pace Coupling | Additive new metrics; surfaces in existing UI automatically |
| O6a | Parquet Export | 1h, zero deps (DuckDB native), utility payoff |
| O5 | Workout Generation | Highest user-facing coaching value |
| O4 | Style Clustering | Research feature; after sklearn decision confirmed |
| O6b | HTML Report | Requires O5 for full value; print CSS involved |
| O7 | Periodization | Uses existing experiment system |
| O9 | Cycling | Config-only; unblock after DB migration |
| O8 | Email Ingest | Infrastructure; IMAP auth overhead |

---

## Verification Protocol (applies to each phase)

1. `cd src/backend && .venv/bin/python -m garminlens.cli validate` — DB integrity
2. `cd src/frontend && npx tsc --noEmit` — TypeScript clean after any frontend change
3. For analytics phases: `garminlens recompute --all` + `garminlens summarize --latest` to confirm new metrics appear
4. Manual smoke test: restart API, open dashboard, verify no console errors

---

Last updated: 2026-02-25
Version: 1.0
