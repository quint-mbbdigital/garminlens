# EXPERIMENTS_AND_COMPARISON.md

## Purpose

Karpathy-style bespoke trackers + Git-style diff tooling.

## Experiment Dashboards

Define in YAML (`config/experiments/templates/`):
- Date window
- Weekly targets
- Scoring weights for any metric

UI shows:
- Weekly rows with progress bars
- “Today” highlight + remaining-to-target
- Multiple concurrent experiments

## Comparison Tooling

- **Swim vs swim** (Git-style):
  - Histograms (pace/strokes/rest)
  - Set structure differences
  - “What broke first” attribution
- **Week vs week**
- “Best representative swim” selector (most typical vs best performance)
- Cluster swims by pattern (speed day / technique day / messy day)

## Configuration Points

- `config/experiments/templates/*.yaml`
- Comparison weights in `config/analytics.yaml`

## Related Documents

- `docs/ANALYTICS.md` — underlying trends
- `docs/VISUALIZATIONS.md` — diff view UI

Last updated: 2026-02-20  
Version: 1.0