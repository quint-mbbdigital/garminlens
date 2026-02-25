# COACHING.md

## Purpose

The structural coaching engine that turns data into **actionable, Garmin-gradeable prescriptions** — never vague vibes.

All heuristics, levers, and triggers live in `config/heuristics/coaching_levers.yaml`.

## Root-Cause Heuristics

After every ingest, engine selects **1–2 primary levers** per session based on:
- Variance spikes → form/consistency
- Stoppage rate → turns/flow
- Pace plateau under stroke constraint → speed mechanics

## Post-Swim Critique

- “What broke first” attribution (pace vs strokes vs rest vs HR)
- One-sentence summary + evidence links to exact lengths/sets

## Prescriptions as Constraints

Every recommendation compiles to:
- Stroke cap
- Rest cap
- Continuous block length
- Pace band
- These are exactly what Garmin can autograde

## “If you only change one thing tomorrow…”

Single highest-leverage constraint + sample set from technique library.

## Technique Focus Library

Drills/sets tagged by problem signature (stored in `config/coaching_library.yaml`).

## Workout Planning & Generation

- Auto-generate sessions from current distributions (easy/moderate/hard bands)
- Periodization templates (onboarding, 8-week block, deload)
- Weekly budget planner (time or session count)
- Session builder with sliders (technique vs aerobic vs speed)

## Notifications & Triggers (all config-driven)

- “Need one quality exposure this week”
- Streak reminders
- Regression alerts (stoppage worsens 2 swims → prescribe flow set)
- Post-swim auto-summary push

## Configuration Points

- `config/heuristics/coaching_levers.yaml` — all weights, thresholds, priority order
- `config/coaching_library.yaml` — drill library + signatures

## Related Documents

- `docs/RECONSTRUCTION.md` — uses sets
- `docs/ANALYTICS.md` — feeds trends
- `docs/VISUALIZATIONS.md` — coach panel UI

Last updated: 2026-02-20  
Version: 1.0