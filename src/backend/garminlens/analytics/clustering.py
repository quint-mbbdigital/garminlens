"""
Session style clustering for GarminLens.

Groups activities into k style clusters using weighted k-means on session-level
computed metrics (e.g. median_swolf, median_pace_per_100m, consistency_score).

All configuration comes from config/analytics.yaml#clustering.
Pure Python implementation — no external ML dependencies.

See docs/OPTIONAL_FEATURES_PLAN.md §Phase O4.
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from dataclasses import dataclass, field

import duckdb
from loguru import logger

from garminlens.config.models import ConfigModel


@dataclass
class ClusterResult:
    """Result of session clustering."""

    cluster_map: dict[str, int]   # activity_id → cluster index (0-based)
    cluster_labels: list[str]     # Display label per cluster
    cluster_colors: list[str]     # Hex color per cluster


def _euclidean(a: list[float], b: list[float]) -> float:
    """Euclidean distance between two equal-length vectors."""
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def _kmeans(
    points: list[list[float]],
    k: int,
    *,
    max_iter: int = 100,
    seed: int = 42,
) -> list[int]:
    """
    Pure-Python k-means++ clustering.

    Returns a list of cluster assignments (0-based int) parallel to `points`.
    When len(points) <= k each point gets its own cluster.
    """
    if len(points) <= k:
        return list(range(len(points)))

    rng = random.Random(seed)
    n_dims = len(points[0])

    # k-means++ initialisation: first centroid random, subsequent proportional to d²
    centroids: list[list[float]] = [list(rng.choice(points))]
    for _ in range(k - 1):
        dists = [min(_euclidean(p, c) ** 2 for c in centroids) for p in points]
        total = sum(dists)
        if total == 0:
            centroids.append(list(rng.choice(points)))
            continue
        r = rng.random() * total
        cumulative = 0.0
        chosen = points[-1]
        for p, d in zip(points, dists):
            cumulative += d
            if cumulative >= r:
                chosen = p
                break
        centroids.append(list(chosen))

    assignments: list[int] = [0] * len(points)
    for _ in range(max_iter):
        # Assignment step
        new_assignments = [
            min(range(k), key=lambda c: _euclidean(p, centroids[c]))
            for p in points
        ]
        if new_assignments == assignments:
            break
        assignments = new_assignments

        # Update step: recompute centroids as mean of assigned points
        new_centroids = [[0.0] * n_dims for _ in range(k)]
        counts = [0] * k
        for p, a in zip(points, assignments):
            for d in range(n_dims):
                new_centroids[a][d] += p[d]
            counts[a] += 1
        for c in range(k):
            if counts[c] > 0:
                centroids[c] = [new_centroids[c][d] / counts[c] for d in range(n_dims)]

    return assignments


class SessionClusterer:
    """Groups sessions into k style clusters using weighted k-means on computed metrics."""

    def __init__(self, conn: duckdb.DuckDBPyConnection, config: ConfigModel) -> None:
        self._conn = conn
        self._config = config

    def compute_clusters(self, activity_type: str = "swim") -> ClusterResult | None:
        """
        Build feature matrix from computed_metrics, standardize, cluster.

        Returns None if clustering is disabled or there are insufficient sessions.
        """
        cfg = self._config.analytics.clustering
        if cfg is None or not cfg.enabled:
            return None

        feature_weights = cfg.feature_weights
        if not feature_weights:
            return None

        metric_ids = list(feature_weights.keys())
        placeholders = ", ".join("?" for _ in metric_ids)

        rows = self._conn.execute(
            f"""
            SELECT cm.activity_id, cm.metric_id, cm.value
            FROM computed_metrics cm
            JOIN activities a ON a.activity_id = cm.activity_id
            WHERE a.activity_type = ?
              AND cm.metric_id IN ({placeholders})
              AND cm.value IS NOT NULL
            ORDER BY cm.activity_id, cm.metric_id
            """,
            [activity_type, *metric_ids],
        ).fetchall()

        # Group by activity_id
        metric_by_activity: dict[str, dict[str, float]] = defaultdict(dict)
        for activity_id, metric_id, value in rows:
            metric_by_activity[activity_id][metric_id] = float(value)

        # Keep only activities with ALL features present
        valid_ids = [
            aid
            for aid, metrics in metric_by_activity.items()
            if all(mid in metrics for mid in metric_ids)
        ]

        if len(valid_ids) < cfg.min_sessions_to_cluster:
            logger.debug(
                f"Clustering skipped: {len(valid_ids)} sessions with complete features "
                f"(need {cfg.min_sessions_to_cluster})"
            )
            return None

        n_feats = len(metric_ids)
        raw = [[metric_by_activity[aid][mid] for mid in metric_ids] for aid in valid_ids]

        # Per-feature standardization (zero mean, unit std)
        feat_means = [sum(r[f] for r in raw) / len(raw) for f in range(n_feats)]
        feat_stds: list[float] = []
        for f in range(n_feats):
            variance = sum((r[f] - feat_means[f]) ** 2 for r in raw) / len(raw)
            feat_stds.append(math.sqrt(variance) if variance > 0 else 1.0)

        weights = [feature_weights.get(mid, 1.0) for mid in metric_ids]
        standardized = [
            [(r[f] - feat_means[f]) / feat_stds[f] * weights[f] for f in range(n_feats)]
            for r in raw
        ]

        k = min(cfg.n_clusters, len(valid_ids))
        assignments = _kmeans(standardized, k)

        cluster_map = {aid: cluster for aid, cluster in zip(valid_ids, assignments)}

        # Labels and colors from config (padded with fallbacks)
        fallback_labels = [f"Style {i + 1}" for i in range(k)]
        fallback_colors = ["#3b82f6", "#10b981", "#f59e0b", "#8b5cf6", "#ef4444"][:k]
        labels = (cfg.cluster_labels + fallback_labels)[:k]
        colors = (cfg.cluster_colors + fallback_colors)[:k]

        logger.debug(
            f"Clustering {len(valid_ids)} sessions into {k} clusters "
            f"({[assignments.count(c) for c in range(k)]} per cluster)"
        )

        return ClusterResult(
            cluster_map=cluster_map,
            cluster_labels=labels,
            cluster_colors=colors,
        )
