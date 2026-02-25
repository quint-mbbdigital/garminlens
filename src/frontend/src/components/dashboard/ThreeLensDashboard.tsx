"use client";
import { useState, useEffect, useCallback } from "react";
import type {
  Activity, ClusterResponse, CoachingCritique, DashboardMetric, Defaults,
  ExperimentSummary, ExperimentWeekRow,
  MetricCatalogEntry, Notification, PRRecord, QualityDashboardResponse,
  ScoreDisplayThresholds, Streak, TrendSeries, UITokens,
} from "@/lib/types";
import { ExperimentRows } from "@/components/dashboard/ExperimentRows";
import { TrendLens } from "@/components/dashboard/TrendLens";
import { AdviceLens } from "@/components/dashboard/AdviceLens";
import { CompareLens } from "@/components/dashboard/CompareLens";
import { ActivityDrawer } from "@/components/dashboard/ActivityDrawer";
import { ActivityFooter } from "@/components/dashboard/ActivityFooter";
import { CommandPalette } from "@/components/CommandPalette";
import { Badge } from "@/components/ui/badge";
import { useUIStore } from "@/lib/store";
import { shortDate } from "@/lib/utils";

interface Props {
  activities: Activity[];
  trends: TrendSeries[];
  prs: Record<string, PRRecord>;
  streak: Streak;
  coaching: CoachingCritique | null;
  experimentWeeks: ExperimentWeekRow[];
  notifications: Notification[];
  latestActivityId: string | undefined;
  /** KPI sparkline definitions from config/ui/tokens.yaml via GET /config/ui-tokens. */
  dashboardMetrics: DashboardMetric[];
  /** Default time window from GET /config/defaults. */
  defaultTimeWindowDays?: 7 | 14 | 28;
  /** Full UI tokens for downstream components. */
  uiTokens: UITokens;
  /** Score bar thresholds from GET /config/defaults. */
  scoreThresholds?: ScoreDisplayThresholds;
  /** Aggregated quality flag report from GET /analytics/quality. */
  quality?: QualityDashboardResponse;
  /** Metric catalog from GET /config/metrics for CommandPalette "Metrics" group. */
  metricCatalog?: MetricCatalogEntry[];
  /** Session style clusters from GET /analytics/clusters — null when insufficient data. */
  clusters?: ClusterResponse | null;
  /** All available experiment templates for the experiment selector. */
  experiments?: ExperimentSummary[];
  /** Activity type for experiment weeks refetch. */
  activityType?: string;
}

export function ThreeLensDashboard({
  activities,
  trends,
  prs,
  streak,
  coaching,
  experimentWeeks,
  notifications,
  latestActivityId,
  dashboardMetrics,
  defaultTimeWindowDays = 28,
  uiTokens,
  scoreThresholds,
  quality,
  metricCatalog,
  clusters,
  experiments = [],
  activityType = "swim",
}: Props) {
  const {
    openPalette,
    toggleUnitSystem,
    unitSystem,
    toggleCompareMode,
    compareMode,
    compareIds,
    openDrawer,
    drawerActivityId,
    timeWindowDays,
    setTimeWindow,
  } = useUIStore();

  const [selectedWeek, setSelectedWeek] = useState<string | null>(null);
  // Focused session index for J/K keyboard nav
  const [focusedIdx, setFocusedIdx] = useState<number>(0);

  // Initialise time window from config default once on mount
  useEffect(() => {
    setTimeWindow(defaultTimeWindowDays);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function handleSelectWeek(weekStart: string) {
    setSelectedWeek((prev) => (prev === weekStart ? null : weekStart));
  }

  // Global keyboard shortcuts
  const handleKeyDown = useCallback((e: KeyboardEvent) => {
    const tag = (document.activeElement as HTMLElement | null)?.tagName ?? "";
    const isEditable = ["INPUT", "TEXTAREA"].includes(tag) ||
      (document.activeElement as HTMLElement | null)?.isContentEditable;
    if (isEditable) return;

    // ⌘U / Ctrl+U — toggle unit system
    if ((e.metaKey || e.ctrlKey) && e.key === "u") {
      e.preventDefault();
      toggleUnitSystem();
      return;
    }

    // D — toggle compare mode
    if (e.key === "d" || e.key === "D") {
      toggleCompareMode();
      return;
    }

    // J/K/Enter — session list navigation: skip when drawer is open (ActivityNav handles it there)
    if (drawerActivityId) return;

    // J — next session (down)
    if (e.key === "j" || e.key === "J") {
      setFocusedIdx((i) => Math.min(i + 1, activities.length - 1));
      return;
    }

    // K — previous session (up)
    if (e.key === "k" || e.key === "K") {
      setFocusedIdx((i) => Math.max(i - 1, 0));
      return;
    }

    // Enter — open focused session in drawer
    if (e.key === "Enter") {
      const focused = activities[focusedIdx];
      if (focused) {
        e.preventDefault();
        openDrawer(focused.activityId);
      }
      return;
    }
  }, [toggleUnitSystem, toggleCompareMode, activities, focusedIdx, openDrawer, drawerActivityId]);

  useEffect(() => {
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [handleKeyDown]);

  return (
    <div className="flex h-screen flex-col overflow-hidden">
      {/* Top bar */}
      <header className="flex items-center justify-between border-b border-border px-4 py-2 flex-shrink-0">
        <div className="flex items-center gap-3">
          <span className="font-semibold text-sm tracking-tight">GarminLens</span>
          <span className="text-text-muted text-xs">&middot;</span>
          <span className="text-text-secondary text-xs">{activities.length} sessions</span>
        </div>
        <div className="flex items-center gap-2">
          {notifications.map((n, i) => (
            <Badge
              key={i}
              color={
                n.severity === "success"
                  ? "hsl(var(--success))"
                  : n.severity === "warning"
                  ? "hsl(var(--warning))"
                  : "hsl(var(--accent))"
              }
            >
              {n.message}
            </Badge>
          ))}

          {/* Unit toggle — ⌘U also triggers */}
          <button
            onClick={toggleUnitSystem}
            className={`text-xs border rounded h-6 px-2 py-1 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 ${
              unitSystem === "yards"
                ? "border-accent text-accent bg-accent/10"
                : "border-border text-text-muted hover:text-text-secondary"
            }`}
            title="Toggle m/y (⌘U)"
            aria-label="Toggle unit system"
          >
            {unitSystem === "yards" ? "yds" : "m"} <span className="opacity-50">⌘U</span>
          </button>

          {/* Compare toggle — D also triggers */}
          <button
            onClick={toggleCompareMode}
            className={`text-xs border rounded h-6 px-2 py-1 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 ${
              compareMode
                ? "border-accent text-accent bg-accent/10"
                : "border-border text-text-muted hover:text-text-secondary"
            }`}
            title="Compare mode (D)"
            aria-label="Toggle compare mode"
          >
            Compare <span className="opacity-50">D</span>
          </button>

          <button
            onClick={openPalette}
            className="text-xs text-text-muted hover:text-text-secondary border border-border rounded h-6 px-2 py-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
            title="Open command palette"
            aria-label="Open command palette"
          >
            ⌘K
          </button>
        </div>
      </header>

      {/* Streak bar */}
      <div className="bg-surface border-b border-border px-4 py-2 text-xs text-text-secondary flex gap-4 flex-shrink-0">
        <span><span className="text-text-primary font-medium">{streak.sessionsThisWeek}</span> sessions this week</span>
        <span><span className="text-text-primary font-medium">{streak.sessionsLast4Weeks}</span> last 4 weeks</span>
        {streak.longestStreakDays > 1 && (
          <span>Longest streak: <span className="text-success font-medium">{streak.longestStreakDays}d</span></span>
        )}
        <span className="ml-auto flex items-center gap-3">
          {streak.lastSessionDate && (
            <span>Last session: <span className="text-text-primary">{shortDate(streak.lastSessionDate ?? "")}</span></span>
          )}
          <span className="text-text-muted">{timeWindowDays}d window</span>
        </span>
      </div>

      {/* 3-lens grid */}
      <main className="flex-1 overflow-hidden grid grid-cols-[280px_1fr_280px] gap-0 divide-x divide-border">
        {/* Left: experiment rows */}
        <aside className="overflow-y-auto p-3">
          <ExperimentRows
            weeks={experimentWeeks}
            prs={prs}
            selectedWeek={selectedWeek}
            onSelectWeek={handleSelectWeek}
            scoreThresholds={scoreThresholds}
            availableExperiments={experiments}
            activityType={activityType}
          />
        </aside>

        {/* Center: trend lens */}
        <section className="overflow-y-auto p-3">
          <TrendLens
            trends={trends}
            prs={prs}
            activities={activities}
            selectedWeek={selectedWeek}
            onClearWeek={() => setSelectedWeek(null)}
            dashboardMetrics={dashboardMetrics}
            activityTypeTokens={uiTokens.activityTypeTokens}
            clusters={clusters}
            focusedIdx={focusedIdx}
            onFocusedIdxChange={setFocusedIdx}
          />
        </section>

        {/* Right: compare lens when compare mode active, otherwise advice lens */}
        <aside className="overflow-y-auto p-3">
          {compareMode ? (
            <div className="flex flex-col gap-3">
              <h2 className="text-xs font-semibold uppercase tracking-widest text-text-primary">Compare</h2>
              <CompareLens idA={compareIds[0]} idB={compareIds[1]} />
            </div>
          ) : (
            <AdviceLens coaching={coaching} latestActivityId={latestActivityId} quality={quality} />
          )}
        </aside>
      </main>

      <ActivityFooter activities={activities} onNavigate={(id) => openDrawer(id)} />

      <CommandPalette activities={activities} activityTypeTokens={uiTokens.activityTypeTokens} metricCatalog={metricCatalog} />

      {/* Activity drawer — slide-in panel, mounted outside the grid */}
      <ActivityDrawer uiTokens={uiTokens} allActivities={activities} />
    </div>
  );
}
