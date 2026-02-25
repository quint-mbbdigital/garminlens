# VISUALIZATIONS.md

## Purpose

Full digital-native UX specification. Dense, dark, keyboard-first, instrument-panel aesthetic.

## Global Structure & Navigation

- Experiment switcher (dropdown / ⌘K)
- Time window control (7/14/28d segmented control in TrendLens; active window shown in streak bar)
- Global search via ⌘K command palette (fuzzy filter by date, distance, activity type, duration)
- Activity type icons (🏊 🏃 🚴) in session list rows and palette results — driven by `activityTypeTokens` in `config/ui/tokens.yaml`
- Persistent compare mode (D key toggle; A/B slot buttons replace session rows)
- Unit toggle (yards/meters) everywhere — ⌘U shortcut
- Keyboard shortcuts footer in ⌘K palette: ↑↓ navigate · ↵ select · Esc close · J/K sessions · D compare · ⌘U units

## High-Signal Overview (3-lens dashboard)

- **Left**: Weekly experiment rows (Karpathy style) — week score bars, SWOLF, targets met.
  Empty state shown when no sessions have been ingested.
- **Center**: Trend lens — 4 KPI sparkline cards (config-driven via `dashboard_metrics` in tokens.yaml)
  + session list with J/K navigation. J/K hint displayed below list.
- **Right**: Advice lens — coaching summary → primary lever → secondary lever → collapsible
  all-levers score bars → collapsible quality flags panel (severity-colored dots).
  Swaps to Compare Lens when compare mode is active.

## Swim-Specific Visualizations

- Per-length timeline: pace bars colored by stroke type + stroke count line (or HR overlay when
  HR data present) + rest markers + set boundary reference lines + brush/zoom. Shows "All rest"
  empty state if no active lengths.
- Set segmentation view with compact summary chips (click to highlight lengths in table)
- Distribution plots (pace, strokes, rest histograms) in tabbed view within ActivityDetail
- Efficiency frontier scatter (pace vs strokes/length, Pareto-optimal points outlined).
  Domain clamped to prevent axis collapse on single-point sessions. Shows "No pace data" empty
  state when no active lengths have both pace and stroke count.
- Consistency panels with IQR ribbons (via DistributionChart)

## Detail Ergonomics

- Right-side drawer (Sheet / slide-in panel): activity → sets → lengths table. Full-page
  `/dashboard/activity/[id]` also works as a deep-link fallback.
- Plain `<table>` for the LengthsTable detail view — faster render, no initialization freeze.
  Rows highlight and auto-scroll to the selected set range (driven by set chip clicks).
- Brush/zoom on length timeline
- Coaching card in ActivityDetail: summary → primary lever → secondary lever →
  collapsible "Coaching signals" all-levers score bars. Matches parity with AdviceLens.

## Empty States

All charts and list panels render a descriptive `EmptyState` component (icon + title +
description) when there is no data to plot, rather than a blank canvas:

| Component | Trigger | Message |
|-----------|---------|---------|
| `SparkLine` | All values null | Stable-height `<div>` placeholder (preserves KPI card layout) |
| `EfficiencyFrontier` | No active lengths with pace + stroke data | "No pace data" |
| `LengthTimeline` | All lengths are rest, no HR | "All rest" |
| `ExperimentRows` — weeks | No weekly data | "No progress data yet" |
| `ExperimentRows` — PRs | No personal records | "No records yet" |

## Interaction Patterns

- Command palette (⌘K) — search all activities by type/date/distance/duration
- Keyboard navigation: J (next session), K (prev session), Enter (open drawer), D (compare mode),
  ⌘U (unit toggle). J/K disabled when drawer is open — handled by ActivityNav inside the drawer.
- J/K hint shown below the session list in TrendLens for discoverability
- Saved views (Technique / Speed / Flow lens) — future work
- Instant PNG export or Markdown workout card — future work

## Visual Design Rules

- Dark instrument-panel theme
- All colors flow from CSS custom properties (`hsl(var(--accent))`, etc.) or config token props.
  Hard-coded hex is only permitted in `config/ui/tokens.yaml`.
- Stroke-type color tokens from `config/ui/tokens.yaml` — never hard-coded in components
- Activity-type color/icon tokens from `activityTypeTokens` in `config/ui/tokens.yaml`
- 8pt grid, restrained accents
- Thin charts, median + IQR, no junk
- Micro-animations only on state change (`isAnimationActive={false}` on all Recharts elements)

## Reporting

- One-page session report (HTML/PDF) — future work
- Weekly report — future work
- Diff report — future work

## Best-in-Class Recommendations (shipped)

1. 3-lens home dashboard
2. Right-side drawer + lengths table
3. Per-length timeline with HR overlay + set boundaries + brush/zoom
4. Efficiency frontier with domain clamping
5. Advice panel with primary + secondary lever + all-levers score bars + quality flags
6. Command palette + compare mode + J/K navigation with hint

## Component Libraries

- https://ui.shadcn.com/
- https://www.radix-ui.com/
- https://recharts.org/
- TanStack Table (https://tanstack.com/table) — available but use only when multi-column
  sort/filter/pinning is genuinely required. Prefer plain `<table>` for simple display tables.

## Related Documents

- `docs/ARCHITECTURE.md` (best-in-class section)
- `docs/CONFIGURATION.md` (ui/tokens.yaml)
- `docs/TECHNICAL_STANDARDS.md` §4 (frontend standards including table and color rules)

Last updated: 2026-02-25
Version: 1.1
