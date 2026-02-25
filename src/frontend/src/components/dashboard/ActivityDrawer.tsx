"use client";
import { useEffect, useState } from "react";
import type {
  Activity, CoachingCritique, Length, MetricValue, Set, UITokens, WorkoutPlan,
} from "@/lib/types";
import { api } from "@/lib/api";
import { useUIStore } from "@/lib/store";
import { Sheet } from "@/components/ui/sheet";
import { ActivityDetail } from "@/components/drawer/ActivityDetail";

interface ActivityDrawerData {
  activity: Activity;
  lengths: Length[];
  sets: Set[];
  metrics: MetricValue[];
  coaching: CoachingCritique | null;
  workout: WorkoutPlan | null;
}

interface Props {
  uiTokens: UITokens;
  allActivities: Activity[];
}

/**
 * Client component that listens to the Zustand drawerActivityId and renders
 * an ActivityDetail inside a Sheet when an id is set.
 *
 * Fetches all 5 data calls in parallel when the id changes.
 * Resets state and cancels in-flight fetches on id change or unmount.
 */
export function ActivityDrawer({ uiTokens, allActivities }: Props) {
  const { drawerActivityId, closeDrawer, openDrawer } = useUIStore();

  const [data, setData] = useState<ActivityDrawerData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!drawerActivityId) {
      setData(null);
      setError(null);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);
    setData(null);

    const id = drawerActivityId;
    Promise.all([
      api.getActivity(id),
      api.getLengths(id),
      api.getSets(id),
      api.getMetrics(id),
      api.getCoaching(id).catch(() => null),
      api.getWorkout(id).catch(() => null),
    ]).then(([activity, lengths, sets, metrics, coaching, workout]) => {
      if (!cancelled) {
        setData({ activity, lengths, sets, metrics, coaching, workout });
        setLoading(false);
      }
    }).catch((err: unknown) => {
      if (!cancelled) {
        setError(err instanceof Error ? err.message : "Failed to load activity");
        setLoading(false);
      }
    });

    return () => { cancelled = true; };
  }, [drawerActivityId]);

  return (
    <Sheet
      open={drawerActivityId !== null}
      onOpenChange={(open) => { if (!open) closeDrawer(); }}
    >
      {loading && (
        <div className="flex flex-col" aria-busy="true" aria-label="Loading activity">
          {/* Nav bar skeleton */}
          <div className="border-b border-border bg-surface px-3 py-2">
            <div className="flex gap-2">
              {[48, 56, 40, 52, 44].map((w, i) => (
                <div key={i} className="skeleton h-5 rounded" style={{ width: w }} />
              ))}
            </div>
          </div>
          {/* Header bar skeleton */}
          <div className="border-b border-border px-4 py-2 flex items-center justify-between">
            <div className="flex flex-col gap-2">
              <div className="skeleton h-4 w-28 rounded" />
              <div className="skeleton h-3 w-40 rounded" />
            </div>
            <div className="flex gap-3">
              <div className="skeleton h-6 w-16 rounded" />
              <div className="skeleton h-6 w-12 rounded" />
            </div>
          </div>
          {/* Set chips skeleton */}
          <div className="px-4 pt-4 flex gap-2">
            {[64, 56, 72, 60].map((w, i) => (
              <div key={i} className="skeleton h-7 rounded" style={{ width: w }} />
            ))}
          </div>
          {/* Chart area skeletons */}
          <div className="p-4 grid grid-cols-2 gap-4">
            <div className="skeleton h-48 rounded border border-border" />
            <div className="skeleton h-48 rounded border border-border" />
          </div>
        </div>
      )}

      {error && (
        <div className="flex flex-col items-center justify-center py-20 gap-3 p-4">
          <span className="text-xs text-error text-center">{error}</span>
          <button
            onClick={() => {
              // Re-trigger the effect by toggling state; use a temp null then re-open
              const id = drawerActivityId;
              if (id) {
                setError(null);
                setLoading(true);
                setData(null);
                Promise.all([
                  api.getActivity(id),
                  api.getLengths(id),
                  api.getSets(id),
                  api.getMetrics(id),
                  api.getCoaching(id).catch(() => null),
                  api.getWorkout(id).catch(() => null),
                ]).then(([activity, lengths, sets, metrics, coaching, workout]) => {
                  setData({ activity, lengths, sets, metrics, coaching, workout });
                  setLoading(false);
                }).catch((err: unknown) => {
                  setError(err instanceof Error ? err.message : "Failed to load activity");
                  setLoading(false);
                });
              }
            }}
            className="text-xs border border-border rounded px-3 py-1 text-text-muted hover:text-text-secondary hover:border-text-muted transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
          >
            Try again
          </button>
        </div>
      )}

      {!loading && !error && data && (
        <div className="animate-fade-in">
        <ActivityDetail
          activity={data.activity}
          lengths={data.lengths}
          sets={data.sets}
          metrics={data.metrics}
          coaching={data.coaching}
          workout={data.workout}
          allActivities={allActivities}
          uiTokens={uiTokens}
          dashboardMetrics={uiTokens.dashboardMetrics}
          onNavigate={(id) => openDrawer(id)}
        />
        </div>
      )}
    </Sheet>
  );
}
