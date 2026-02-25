"""
Workout auto-generation for GarminLens.

Generates a structured next-session workout plan from the primary coaching lever
and the session's computed metrics. All workout templates live in
config/heuristics/coaching_levers.yaml — no domain values here.

See docs/OPTIONAL_FEATURES_PLAN.md §Phase O5.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from garminlens.analytics.coaching import SessionCritique
from garminlens.config.models import ConfigModel


@dataclass
class WorkoutSet:
    """A single structured set within a workout plan."""
    reps: int
    distance_m: float
    rest_seconds: float
    intensity: str              # "easy" | "moderate" | "hard"
    stroke: str | None          # Specific stroke or None (use session default)
    target_hint: str | None     # Human-readable cue for this set


@dataclass
class WorkoutPlan:
    """A complete auto-generated next-session workout plan."""
    activity_id: str            # The session this was generated from
    focus: str                  # "technique" | "speed" | "aerobic"
    sets: list[WorkoutSet] = field(default_factory=list)
    rationale: str = ""         # One-sentence "why this workout"
    primary_stroke: str | None = None

    @property
    def total_distance_m(self) -> float:
        return sum(s.reps * s.distance_m for s in self.sets)

    @property
    def estimated_duration_minutes(self) -> int:
        """Rough estimate: swim time at 2min/100m + rest time."""
        swim_seconds = sum(s.reps * s.distance_m * 2.0 / 100.0 * 60.0 for s in self.sets)
        rest_seconds = sum(s.reps * s.rest_seconds for s in self.sets)
        return max(20, int((swim_seconds + rest_seconds) / 60))

    def as_markdown(self) -> str:
        """Format the workout as a Markdown snippet for copy-paste."""
        lines = [
            f"## Next Workout — {self.focus.title()} Focus",
            f"*{self.rationale}*",
            "",
            "| Set | Reps × Dist | Rest | Intensity | Cue |",
            "|-----|-------------|------|-----------|-----|",
        ]
        for i, s in enumerate(self.sets, 1):
            stroke_label = s.stroke or (self.primary_stroke or "swim")
            dist_label = f"{s.reps}×{int(s.distance_m)}m {stroke_label}"
            rest_label = f"{int(s.rest_seconds)}s"
            hint = s.target_hint or "—"
            lines.append(f"| {i} | {dist_label} | {rest_label} | {s.intensity} | {hint} |")
        lines += [
            "",
            f"**Total:** {int(self.total_distance_m)}m · ~{self.estimated_duration_minutes} min",
        ]
        return "\n".join(lines)


class WorkoutGenerator:
    """
    Generates a WorkoutPlan from a SessionCritique and coaching lever config.

    The workout template is taken from the primary lever's `workout_template`
    field in config/heuristics/coaching_levers.yaml. If no template is defined
    for the primary lever, falls back to the secondary lever, then to a generic
    aerobic plan.
    """

    _GENERIC_SETS: list[dict] = [
        {"reps": 4, "distance_m": 100, "rest_seconds": 30, "intensity": "moderate",
         "stroke": None, "target_hint": "Steady aerobic pace — focus on breathing rhythm"},
        {"reps": 6, "distance_m": 50, "rest_seconds": 20, "intensity": "easy",
         "stroke": None, "target_hint": "Cool-down — relax and feel the water"},
    ]

    def __init__(self, config: ConfigModel) -> None:
        self._config = config

    def generate(
        self,
        critique: SessionCritique,
        primary_stroke: str | None = None,
    ) -> WorkoutPlan:
        """
        Generate a WorkoutPlan for the next session.

        Args:
            critique:      The coaching critique for the most recent session.
            primary_stroke: Dominant stroke type from session data (used as default).

        Returns:
            A WorkoutPlan with structured sets.
        """
        levers = self._config.coaching_levers.levers

        # Try primary lever template, then secondary, then generic
        template: dict | None = None
        rationale = "General aerobic development workout."
        for lever_result in [critique.primary_lever, critique.secondary_lever]:
            if lever_result is None:
                continue
            lever_cfg = levers.get(lever_result.lever_id)
            if lever_cfg and lever_cfg.workout_template:
                template = lever_cfg.workout_template
                rationale = lever_cfg.prescription if hasattr(lever_cfg, "prescription") else lever_result.prescription
                break

        if template is None:
            template = {"focus": "aerobic", "sets": self._GENERIC_SETS}

        focus = template.get("focus", "aerobic")
        raw_sets = template.get("sets", self._GENERIC_SETS)

        workout_sets = [
            WorkoutSet(
                reps=int(s.get("reps", 1)),
                distance_m=float(s.get("distance_m", 100)),
                rest_seconds=float(s.get("rest_seconds", 30)),
                intensity=str(s.get("intensity", "moderate")),
                stroke=s.get("stroke"),  # None = use primary stroke
                target_hint=s.get("target_hint"),
            )
            for s in raw_sets
        ]

        return WorkoutPlan(
            activity_id=critique.activity_id,
            focus=focus,
            sets=workout_sets,
            rationale=rationale,
            primary_stroke=primary_stroke,
        )
