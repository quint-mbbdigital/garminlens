# CONFIGURATION.md

## Purpose

This folder is the **single source of truth** for all domain-specific logic in GarminLens.

**Golden Rule** (enforced by CLAUDE.md and TECHNICAL_STANDARDS.md):  
**Never** put any sport-specific value, label, color, formula, weight, heuristic, or UI token inside `src/`.  
Everything that could ever differ by activity type, user preference, or future sport lives here.

This design makes the core 100% generic and allows adding running, cycling, strength training, or even “custom lab test” activities by editing YAML only.

## Config Loading Rules

- All files in `config/` are loaded at startup by `src/backend/config/loader.py`.
- Loaded into a single typed `ConfigModel` (Pydantic v2) defined in `src/backend/config/models.py`.
- Hot-reload supported in development (watch `config/` and restart FastAPI on change).
- Validation happens on every load — invalid config = immediate startup error with clear message.
- Default values live in `config/defaults.yaml` (never overridden in code).
- User overrides go in `config/local.yaml` (git-ignored) or per-activity overrides.

## Folder Structure

```
config/
├── main.yaml                  # Global settings, version, enabled activities
├── activities.yaml            # Activity type definitions (swim, run, …)
├── defaults.yaml              # All fallback values and UI defaults
├── analytics.yaml             # Trend windows, consistency weights, frontier config
├── pool.yaml                  # Pool lengths, unit conversions, inference rules
├── units.yaml                 # Master unit conversion table (yards ↔ meters, etc.)
├── quality_flags.yaml         # Quality flag severity mapping (high / medium / low)
├── metrics/
│   ├── common.yaml            # Shared metrics (distance, duration)
│   ├── swim.yaml              # Swim-specific metrics (pace, SWOLF, DPS, consistency…)
│   └── run.yaml               # Run metrics (pace/km, duration, avg HR)
├── heuristics/
│   ├── set_reconstruction.yaml
│   ├── coaching_levers.yaml
│   └── quality_checks.yaml
├── experiments/
│   └── templates/
│       └── default_swim.yaml  # Default Karpathy-style experiment preset
└── ui/
    ├── tokens.yaml            # Activity type tokens, stroke tokens, dashboard metrics
    ├── labels.yaml            # All translatable strings / UI text
    └── themes.yaml            # Dark/light + accent palette
```

## File-by-File Responsibilities

### `main.yaml`
```yaml
config_version: 1.0
enabled_activities: ["swim"]
default_activity: "swim"
data_directory: "../data"
log_level: "INFO"
```

### `activities.yaml`
Defines every supported activity type + its primary data model.

Example:
```yaml
activities:
  swim:
    display_name: "Swim"
    icon: "🏊"
    primary_table: "activities_swim"
    length_table: "lengths_swim"
    supports_lengths: true
    supports_hr: true
    default_pool_length_m: 25.0
```

### `metrics/*.yaml`
Every metric is declared here with:
- `id`, `display_name`, `unit`, `category` (session / set / length)
- `source_fields` (raw FIT fields used)
- `formula` (Polars expression string or reference to registered function)
- `cacheable: true`
- `ui: { sparkline: true, frontier_axis: "x" }`

Example swim metric:
```yaml
metrics:
  swolf:
    display_name: "SWOLF"
    unit: "score"
    category: "length"
    source_fields: ["time_seconds", "stroke_count", "distance_m"]
    formula: "distance_m / (time_seconds / 60) + stroke_count"   # classic SWOLF per 25m
    higher_is_better: false
    frontier_x: "pace_per_100m"
    frontier_y: "strokes_per_length"
```

### `pool.yaml`
All pool inference and conversion rules (25y, 25m, 50m, SCM, SCY, etc.).

### `heuristics/*.yaml`
Weights and thresholds used by reconstruction and coaching engines. All numbers live here.

Example set reconstruction:
```yaml
set_reconstruction:
  max_rest_gap_seconds: 15
  pace_change_threshold_pct: 8.0
  stroke_change_counts_as_new_set: true
  minimum_lengths_per_set: 2
```

### `ui/tokens.yaml`
Visual design tokens served to the frontend via `GET /config/ui-tokens`. Contains four sections:

- `activity_type_tokens` — icon + accent color per activity type (used in session list rows, CommandPalette results)
- `stroke_tokens` — color, muted color, icon, short code, display name per stroke type (drives Recharts series colors)
- `set_tokens` + `rest_token` — set-chip colors and rest-period color
- `dashboard_metrics` — the 4 KPI sparkline card definitions for the Trend Lens (metric id, label, color, format type)

```yaml
activity_type_tokens:
  swim:
    icon: "🏊"
    color: "#3b82f6"
  run:
    icon: "🏃"
    color: "#10b981"

stroke_tokens:
  freestyle:
    color: "#3b82f6"
    color_muted: "#1d4ed8"
    icon: "~"
    short: "FR"
    display_name: "Freestyle"

dashboard_metrics:
  - id: median_swolf
    label: SWOLF
    color: "#3b82f6"
    higher_is_better: false
    format_type: score
```

### `quality_flags.yaml`
Maps known quality flag names (as stored in `activities.metadata.quality_flags`) to severity
levels consumed by the frontend AdviceLens panel. Unknown flag names default to `"medium"` at
query time — adding a new flag here requires no code change.

```yaml
config_version: "1.0"
flag_severity:
  low_speed_implausibility: high   # Data likely corrupt — should be investigated
  implausible_swolf: high
  gps_dropout: medium
  pool_confidence_low: medium
  hr_data_gap: low
  missing_stroke_type: low
  mixed_stroke_session: low
  timezone_mismatch: low
```

Severity values control AdviceLens dot color: `high` → error-red, `medium` → warning-amber,
`low` → muted. Served via `GET /analytics/quality` as the `severity` field on each flag summary.

### `experiments/templates/`
YAML files that define complete experiment presets (date window, target metrics, scoring weights).

## Extending the System (Step-by-Step)

To add a **new activity** (e.g., “bike”):
1. Add entry to `activities.yaml` (display_name, icon, primary_table, supports_lengths, etc.)
2. Create `metrics/bike.yaml` with metric definitions
3. Add any new heuristics to `heuristics/` if needed
4. Update `main.yaml` `enabled_activities` list
5. Add an entry to `activity_type_tokens` in `ui/tokens.yaml` (icon + accent color)
6. No changes to `src/` required

To add a **new metric**:
1. Define it in the appropriate `metrics/*.yaml`
2. (Optional) Register a custom Polars UDF in `src/backend/metrics/registry.py` **only** if the formula cannot be expressed in YAML
3. Core engine will automatically compute, cache, and expose it

To change **coaching advice**:
Edit `heuristics/coaching_levers.yaml` only.

## Config Versioning & Migrations

- `config_version` in `main.yaml`
- On load, `config/migrator.py` runs any needed transformations
- Migration scripts live in `config/migrations/`
- Old config files are never deleted — timestamped backups created automatically

## Best Practices

- Keep every YAML file < 300 lines (split when needed)
- Add extensive comments (`#` for context, especially “why this threshold”)
- Use consistent naming: `snake_case` for keys
- All numeric thresholds must have a comment explaining source (literature, personal testing, Garmin quirk, etc.)
- When in doubt, put it in config — even if it feels like “code”

## Validation

Pydantic `ConfigModel` enforces:
- Required fields
- Type safety
- Cross-reference integrity (e.g., metric references valid source_fields)
- No duplicate IDs

Startup will fail loudly with exact file + line if anything is wrong.
