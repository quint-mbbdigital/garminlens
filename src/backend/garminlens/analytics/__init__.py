"""
Analytics & Coaching package for GarminLens.

Public API:
    TrendsComputer      — rolling 7/14/28d metric time series
    PRTracker           — personal records and streaks
    ExperimentEngine    — Karpathy-style weekly experiment scoring
    CoachingEngine      — lever selection, critique, prescriptions
    NotificationEngine  — trigger-based alerts

All thresholds and window definitions live in config/ only.
See docs/ANALYTICS.md, docs/COACHING.md, docs/EXPERIMENTS_AND_COMPARISON.md.
"""

from garminlens.analytics.coaching import CoachingEngine
from garminlens.analytics.experiments import ExperimentEngine
from garminlens.analytics.notifications import NotificationEngine
from garminlens.analytics.pr_tracker import PRTracker
from garminlens.analytics.trends import TrendsComputer

__all__ = [
    "CoachingEngine",
    "ExperimentEngine",
    "NotificationEngine",
    "PRTracker",
    "TrendsComputer",
]
