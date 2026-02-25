"use client";
import { X, Trophy } from "lucide-react";
import type { Activity, ClusterResponse, DashboardMetric, PRRecord, TrendSeries, UITokens } from "@/lib/types";
import { SparkLine } from "@/components/charts/SparkLine";
import { Kbd } from "@/components/ui/kbd";
import { formatPace, formatDistance, formatDelta, shortDate } from "@/lib/utils";
import { useUIStore } from "@/lib/store";

interface Props {
  trends: TrendSeries[];
  prs: Record<string, PRRecord>;
  activities: Activity[];
  selectedWeek?: string | null;
  onClearWeek?: () => void;
  /** KPI cards driven by config/ui/tokens.yaml via GET /config/ui-tokens. */
  dashboardMetrics: DashboardMetric[];
  /** Activity type tokens for icons in session list. */
  activityTypeTokens?: UITokens["activityTypeTokens"];
  /** Session style clusters from GET /analytics/clusters. */
  clusters?: ClusterResponse | null;
  /** Currently keyboard-focused session index (J/K navigation from parent). */
  focusedIdx?: number;
  onFocusedIdxChange?: (idx: number) => void;
}

/**
 * Format functions keyed by the formatType string from config/ui/tokens.yaml.
 * Adding a new format_type only requires an entry here — no other changes.
 */
const FORMAT_FNS: Record<string, (v: number) => string> = {
  score:     (v) => v.toFixed(1),
  pace:      (v) => formatPace(v).split("/")[0],
  distance:  (v) => formatDistance(v),
  score_100: (v) => v.toFixed(0),
};

/** Delta formatters for metrics where the sign+unit matters (e.g. pace). */
const DELTA_FORMAT_FNS: Partial<Record<string, (v: number, unit: "meters" | "yards") => string>> = {
  pace: (v, unit) => (v >= 0 ? "+" : "-") + formatPace(Math.abs(v), unit).split("/")[0],
};

/** Format overrides that respect the active unit system. */
const FORMAT_FNS_UNIT: Partial<Record<string, (v: number, unit: "meters" | "yards") => string>> = {
  pace:     (v, unit) => formatPace(v, unit).split("/")[0],
  distance: (v, unit) => formatDistance(v, unit),
};

const TIME_WINDOWS: Array<7 | 14 | 28> = [7, 14, 28];

export function TrendLens({
  trends, prs, activities, selectedWeek, onClearWeek, dashboardMetrics,
  activityTypeTokens = {},
  clusters,
  focusedIdx = 0, onFocusedIdxChange,
}: Props) {
  const {
    unitSystem,
    timeWindowDays,
    setTimeWindow,
    compareMode,
    compareIds,
    setCompareId,
    openDrawer,
  } = useUIStore();
  const trendMap = Object.fromEntries(trends.map((t) => [t.metricId, t]));

  // Filter activities to selected week when set
  const displayedActivities = selectedWeek
    ? activities.filter((a) => {
        const start = new Date(selectedWeek).getTime();
        const end = start + 7 * 24 * 60 * 60 * 1000;
        const t = new Date(a.startTs).getTime();
        return t >= start && t < end;
      })
    : activities;

  // Resolve sparkline colors from config (not hardcoded)
  const swolfColor = dashboardMetrics.find((m) => m.id === "median_swolf")?.color ?? "hsl(var(--accent))";
  const paceColor  = dashboardMetrics.find((m) => m.id === "median_pace_per_100m")?.color ?? "hsl(var(--success))";

  // Map time window to rolling array key
  const rollingKey: Record<7 | 14 | 28, "rolling7D" | "rolling14D" | "rolling28D"> = {
    7: "rolling7D", 14: "rolling14D", 28: "rolling28D",
  };

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <h2 className="text-xs font-semibold uppercase tracking-widest text-text-primary">Trends</h2>
        {selectedWeek && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-text-muted">Week of {shortDate(selectedWeek)}</span>
            <button
              onClick={onClearWeek}
              className="text-text-muted hover:text-text-secondary leading-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
              title="Show all sessions"
              aria-label="Clear week filter"
            >
              <X size={12} aria-hidden="true" />
            </button>
          </div>
        )}
      </div>

      {/* Time window segmented control */}
      <div className="flex items-center gap-1">
        <span className="text-2xs text-text-muted mr-1">Window:</span>
        {TIME_WINDOWS.map((w) => (
          <button
            key={w}
            onClick={() => setTimeWindow(w)}
            className={`text-2xs px-2 py-px rounded border transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 ${
              timeWindowDays === w
                ? "border-accent text-accent bg-accent/10"
                : "border-border text-text-muted hover:text-text-secondary"
            }`}
          >
            {w}d
          </button>
        ))}
        <span className="ml-auto text-2xs text-text-muted">δ Change vs 28-day avg</span>
      </div>

      {/* 4 KPI cards — driven by config/ui/tokens.yaml via dashboardMetrics prop */}
      <div className="grid grid-cols-2 gap-2">
        {dashboardMetrics.map(({ id, label, color, higherIsBetter, formatType }) => {
          const formatFn   = FORMAT_FNS_UNIT[formatType] ?? FORMAT_FNS[formatType] ?? ((v: number) => v.toFixed(1));
          const format     = (v: number) => formatFn(v, unitSystem);
          const deltaFormatFn = DELTA_FORMAT_FNS[formatType];
          const deltaFormat   = deltaFormatFn ? (v: number) => deltaFormatFn(v, unitSystem) : undefined;
          const series     = trendMap[id];
          if (!series) return null;

          // Use rolling array matching selected time window
          const rollingData = series[rollingKey[timeWindowDays]];
          const sparkData = rollingData != null && rollingData.length > 0
            ? (rollingData.filter((v): v is number => v !== null))
            : series.points.map((p) => p.value).filter((v): v is number => v !== null);

          const latest = series.latestValue;
          const latestPoint = series.points[series.points.length - 1];
          const ciLower = latestPoint?.ciLower;
          const ciUpper = latestPoint?.ciUpper;
          const { text: rawDelta, positive } = formatDelta(series.delta28D, higherIsBetter);
          const deltaText = deltaFormat && series.delta28D != null
            ? deltaFormat(series.delta28D)
            : rawDelta;

          return (
            <div key={id} className="rounded border border-border bg-surface p-3 hover:border-accent/60 hover:scale-[1.01] transition-all duration-[150ms]">
              <div className="flex items-start justify-between mb-1">
                <span className="text-xs text-text-secondary">{label}</span>
                <span className={`text-xs tabular-nums ${positive ? "text-success" : "text-error"}`}>
                  {deltaText}
                </span>
              </div>
              <div className="text-xl font-bold leading-none tabular-nums" style={{ color }}>
                {latest != null ? format(latest) : "—"}
              </div>
              {ciLower != null && ciUpper != null && (
                <div className="text-2xs text-text-muted tabular-nums mt-0.5">
                  ±{format(Math.abs(ciUpper - ciLower) / 2)}
                </div>
              )}
              <div className="mt-1">
                <SparkLine data={sparkData} color={color} height={28} label={label} />
                <div className="text-2xs text-text-secondary text-right mt-1 tabular-nums">
                  {sparkData.length} sessions
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Activity list */}
      <div className="mt-2">
        <h3 className="text-xs text-text-secondary mb-2">Sessions</h3>
        <div className="flex flex-col gap-1">
          {displayedActivities.slice(0, 14).map((a, idx) => {
            const swolfSeries = trendMap["median_swolf"];
            const paceSeries  = trendMap["median_pace_per_100m"];
            const swolf = swolfSeries?.points.find((p) => p.activityId === a.activityId);
            const pace  = paceSeries?.points.find((p) => p.activityId === a.activityId);
            const isPR  = prs["median_swolf"]?.activityId === a.activityId;
            const isFocused = idx === focusedIdx;
            const typeToken = activityTypeTokens[a.activityType];
            const clusterIdx = clusters?.clusterMap[a.activityId];
            const clusterColor = clusterIdx != null ? (clusters?.clusterColors[clusterIdx] ?? null) : null;
            const clusterLabel = clusterIdx != null ? (clusters?.clusterLabels[clusterIdx] ?? null) : null;

            // Compare mode: show slot buttons instead of navigation
            if (compareMode) {
              const slotA = compareIds[0] === a.activityId;
              const slotB = compareIds[1] === a.activityId;

              return (
                <div
                  key={a.activityId}
                  className={`flex items-center gap-2 rounded px-2 py-2 text-xs transition-colors ${
                    slotA || slotB ? "bg-surface-elevated" : "hover:bg-surface-elevated/50"
                  }`}
                >
                  {/* Slot A button */}
                  <button
                    onClick={() => setCompareId(0, a.activityId)}
                    className={`text-2xs w-5 h-5 rounded flex items-center justify-center border flex-shrink-0 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 ${
                      slotA
                        ? "border-accent bg-accent text-background font-bold"
                        : "border-border text-text-muted hover:border-accent/50 hover:text-accent"
                    }`}
                    title="Set as session A"
                  >
                    A
                  </button>
                  {/* Slot B button */}
                  <button
                    onClick={() => setCompareId(1, a.activityId)}
                    className={`text-2xs w-5 h-5 rounded flex items-center justify-center border flex-shrink-0 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 ${
                      slotB
                        ? "border-accent bg-accent/20 text-accent font-bold"
                        : "border-border text-text-muted hover:border-accent/50 hover:text-accent"
                    }`}
                    title="Set as session B"
                  >
                    B
                  </button>
                  {typeToken && <span aria-hidden="true" className="text-xs">{typeToken.icon}</span>}
                  {clusterColor && (
                    <span
                      title={clusterLabel ?? undefined}
                      className="w-1.5 h-1.5 rounded-full flex-shrink-0"
                      style={{ backgroundColor: clusterColor }}
                      aria-label={clusterLabel ?? "Cluster"}
                    />
                  )}
                  <span className="text-text-muted w-16 flex-shrink-0">{shortDate(a.startTs ?? "")}</span>
                  <span className="text-text-secondary w-16 flex-shrink-0">
                    {unitSystem === "yards"
                      ? `${Math.round((a.distanceM ?? 0) / 0.9144)}y`
                      : `${a.distanceM?.toFixed(0)}m`}
                  </span>
                  {swolf && <span className="font-medium tabular-nums" style={{ color: swolfColor }}>{swolf.value.toFixed(1)}</span>}
                  {isPR && <Trophy size={10} className="ml-auto text-success" aria-label="Personal record" />}
                </div>
              );
            }

            // Normal mode: open drawer on click
            return (
              <button
                key={a.activityId}
                onClick={() => {
                  onFocusedIdxChange?.(idx);
                  openDrawer(a.activityId);
                }}
                className={`flex items-center gap-2 rounded px-2 py-2 text-xs transition-colors group text-left w-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 ${
                  isFocused ? "bg-accent/10 ring-1 ring-accent/40" : "hover:bg-surface-elevated"
                }`}
              >
                {typeToken && <span aria-hidden="true" className="text-xs">{typeToken.icon}</span>}
                {clusterColor && (
                  <span
                    title={clusterLabel ?? undefined}
                    className="w-1.5 h-1.5 rounded-full flex-shrink-0"
                    style={{ backgroundColor: clusterColor }}
                    aria-label={clusterLabel ?? "Cluster"}
                  />
                )}
                <span className="text-text-muted w-16 flex-shrink-0">{shortDate(a.startTs ?? "")}</span>
                <span className="text-text-secondary w-16 flex-shrink-0">
                  {unitSystem === "yards"
                    ? `${Math.round((a.distanceM ?? 0) / 0.9144)}y`
                    : `${a.distanceM?.toFixed(0)}m`}
                </span>
                {swolf && <span className="font-medium tabular-nums" style={{ color: swolfColor }}>{swolf.value.toFixed(1)}</span>}
                {pace && <span className="text-text-muted tabular-nums" style={{ color: paceColor }}>{formatPace(pace.value, unitSystem).split("/")[0]}</span>}
                {isPR && <Trophy size={10} className="ml-auto text-success" aria-label="Personal record" />}
              </button>
            );
          })}
        </div>

        {/* Phase 4b: J/K navigation hint */}
        {!compareMode && displayedActivities.length > 1 && (
          <p className="text-2xs text-text-muted mt-2 text-right">
            <Kbd>J</Kbd> / <Kbd>K</Kbd> to navigate · <Kbd>↵</Kbd> to open
          </p>
        )}
      </div>
    </div>
  );
}
