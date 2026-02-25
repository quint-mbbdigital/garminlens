"use client";
import { useState, useMemo } from "react";
import { AppTooltip } from "@/components/ui/tooltip";
import * as Tabs from "@radix-ui/react-tabs";
import type {
  Activity, CoachingCritique, DashboardMetric, Length,
  MetricValue, ScoreDisplayThresholds, Set, UITokens, WorkoutPlan,
} from "@/lib/types";
import { LengthTimeline } from "@/components/charts/LengthTimeline";
import { EfficiencyFrontier } from "@/components/charts/EfficiencyFrontier";
import { DistributionChart } from "@/components/charts/DistributionChart";
import { SetChips } from "@/components/drawer/SetChips";
import { LengthsTable } from "@/components/drawer/LengthsTable";
import { ActivityNav } from "@/components/dashboard/ActivityNav";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { ScoreBar } from "@/components/ui/score-bar";
import { formatDistance, formatDuration, formatPace } from "@/lib/utils";
import { useUIStore } from "@/lib/store";

interface Props {
  activity: Activity;
  lengths: Length[];
  sets: Set[];
  metrics: MetricValue[];
  coaching: CoachingCritique | null;
  allActivities?: Activity[];
  /** UI design tokens from GET /config/ui-tokens — provides stroke colors, set tokens. */
  uiTokens: UITokens;
  /** Dashboard metric definitions — used for distribution chart color lookup. */
  dashboardMetrics?: DashboardMetric[];
  /** Score bar thresholds from GET /config/defaults. */
  scoreThresholds?: ScoreDisplayThresholds;
  /** When provided, chip/session navigation calls this instead of router.push (drawer mode). */
  onNavigate?: (activityId: string) => void;
  /** Generated workout plan from GET /coaching/{id}/workout — optional. */
  workout?: WorkoutPlan | null;
}

export function ActivityDetail({
  activity, lengths, sets, metrics, coaching, allActivities, uiTokens,
  dashboardMetrics = [], scoreThresholds = { good: 80, ok: 50 }, onNavigate, workout,
}: Props) {
  const { unitSystem } = useUIStore();
  const [selectedSet, setSelectedSet] = useState<number | null>(null);

  const metricMap = Object.fromEntries(metrics.map((m) => [m.metricId, m]));
  const swolf = metricMap["median_swolf"]?.value;
  const pace  = metricMap["median_pace_per_100m"]?.value;
  const consistencyScore = metricMap["consistency_score"]?.value;
  const dist  = activity.distanceM ?? 0;
  const dur   = activity.durationSeconds ?? 0;

  // Average HR across active lengths
  const activeHrs = lengths
    .filter((l) => l.isActive && l.hrAvgBpm != null)
    .map((l) => l.hrAvgBpm as number);
  const avgHr = activeHrs.length > 0
    ? Math.round(activeHrs.reduce((a, b) => a + b, 0) / activeHrs.length)
    : null;

  // Compute length-number range for each set (sequential + contiguous)
  const setRanges = useMemo((): Map<number, [number, number]> => {
    const sorted = [...sets].sort((a, b) => a.setNumber - b.setNumber);
    const map = new Map<number, [number, number]>();
    let cursor = 1;
    for (const s of sorted) {
      map.set(s.setNumber, [cursor, cursor + s.lengthCount - 1]);
      cursor += s.lengthCount;
    }
    return map;
  }, [sets]);

  const highlightRange: [number, number] | undefined =
    selectedSet !== null ? setRanges.get(selectedSet) : undefined;

  function handleSetSelect(setNumber: number) {
    setSelectedSet((prev) => (prev === setNumber ? null : setNumber));
  }

  // Distribution data arrays
  const activeLengths = lengths.filter((l) => l.isActive);
  const paceDist = activeLengths
    .map((l) => l.paceSecondsPer100M)
    .filter((v): v is number => v != null);
  const strokesDist = activeLengths
    .map((l) => l.strokeCount)
    .filter((v): v is number => v != null);
  const restDist = lengths
    .filter((l) => !l.isActive)
    .map((l) => l.timeSeconds)
    .filter((v): v is number => v != null);

  // Color lookup for distribution charts — config-driven via dashboardMetrics
  const paceColor   = dashboardMetrics.find((m) => m.id === "median_pace_per_100m")?.color ?? "hsl(var(--success))";
  // Strokes are a "count" metric — use the score_100 card color (consistency) as fallback
  const strokeColor = dashboardMetrics.find((m) => m.id === "median_strokes_per_length")?.color
    ?? dashboardMetrics.find((m) => m.formatType === "score_100")?.color
    ?? "hsl(var(--accent))";
  const restColor   = "hsl(var(--text-muted))";

  return (
    <div className="min-h-full bg-background flex flex-col">
      {/* Session navigation */}
      {allActivities && allActivities.length > 0 && (
        <ActivityNav
          activities={allActivities}
          currentActivityId={activity.activityId}
          onNavigate={onNavigate}
        />
      )}

      {/* Activity header */}
      <div className="flex-shrink-0 border-b border-border px-4 py-2 flex items-center justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-sm font-semibold leading-tight">
            {new Date(activity.startTs).toLocaleDateString("en-US", {
              weekday: "short", month: "short", day: "numeric",
            })}
          </h1>
          <p className="text-xs text-text-secondary mt-1">
            {formatDistance(dist, unitSystem)}
            {" · "}{formatDuration(dur)}
            {sets.length > 0 && ` · ${sets.length} sets`}
            {avgHr ? ` · ${avgHr} bpm` : ""}
          </p>
        </div>
        <div className="flex items-center gap-4 flex-shrink-0">
          {/* Report link */}
          <a
            href={`/dashboard/activity/${activity.activityId}/report`}
            target="_blank"
            rel="noopener noreferrer"
            className="text-2xs text-text-muted border border-border rounded px-2 py-px hover:text-text-secondary hover:border-text-muted transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
            aria-label="Open printable session report"
          >
            Report ↗
          </a>
          {/* Consistency score bar */}
          {consistencyScore != null && (
            <div className="flex flex-col items-end gap-1">
              <ScoreBar
                score={consistencyScore}
                thresholds={scoreThresholds}
                showValue
                barWidth="w-16"
                barHeight="h-1.5"
              />
              <div className="text-2xs text-text-muted uppercase tracking-wide">Consistency</div>
            </div>
          )}
          {swolf && (
            <div className="text-right">
              <div className="text-xl font-bold tabular-nums">{swolf.toFixed(1)}</div>
              <div className="text-2xs text-text-muted uppercase tracking-wide">SWOLF</div>
            </div>
          )}
          {pace && (
            <div className="text-right">
              <div className="text-sm font-semibold tabular-nums text-success">{formatPace(pace, unitSystem)}</div>
              <div className="text-2xs text-text-muted uppercase tracking-wide">Pace</div>
            </div>
          )}
        </div>
      </div>

      {/* Scrollable content */}
      <div className="flex-1 overflow-y-auto p-4">

        {/* Set chips */}
        {sets.length > 0 && (
          <div className="mb-4">
            <SetChips
              sets={sets}
              setTokens={uiTokens.setTokens}
              unitSystem={unitSystem}
              onSelect={handleSetSelect}
              selectedSet={selectedSet}
            />
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {/* Length timeline */}
          <Card>
            <CardHeader><CardTitle>Length Timeline</CardTitle></CardHeader>
            <LengthTimeline
              lengths={lengths}
              strokeColors={uiTokens.strokeTokens}
              unitSystem={unitSystem}
              sets={sets}
              setTokens={uiTokens.setTokens}
            />
            <p className="mt-1 text-xs text-text-muted px-4 pb-2">
              Bars = pace by stroke · Line = stroke count · Gray = rest
            </p>
          </Card>

          {/* Efficiency frontier */}
          <Card>
            <CardHeader><CardTitle>Efficiency Frontier</CardTitle></CardHeader>
            <EfficiencyFrontier lengths={lengths} strokeColors={uiTokens.strokeTokens} />
            <p className="mt-1 text-xs text-text-muted px-4 pb-2">
              Pace vs strokes/length · Outlined = Pareto-optimal
            </p>
          </Card>
        </div>

        {/* Distributions */}
        <Card className="mt-4">
          <CardHeader><CardTitle>Distributions</CardTitle></CardHeader>
          <div className="px-4 pb-4">
            <Tabs.Root defaultValue="pace">
              <Tabs.List className="flex gap-1 mb-3 border-b border-border pb-1">
                {[
                  { value: "pace", label: "Pace" },
                  { value: "strokes", label: "Stroke Count" },
                  { value: "rest", label: "Rest" },
                ].map(({ value, label }) => (
                  <Tabs.Trigger
                    key={value}
                    value={value}
                    className="outline-none text-xs px-3 py-1 rounded-t border border-transparent text-text-muted
                      data-[state=active]:text-text-primary data-[state=active]:border-accent/50
                      data-[state=active]:bg-accent/10 hover:text-text-secondary transition-colors
                      focus-visible:ring-2 focus-visible:ring-accent/60"
                  >
                    {label}
                  </Tabs.Trigger>
                ))}
              </Tabs.List>
              <Tabs.Content value="pace">
                <DistributionChart
                  data={paceDist}
                  color={paceColor}
                  label="Pace"
                  bins={10}
                  formatType="pace"
                />
              </Tabs.Content>
              <Tabs.Content value="strokes">
                <DistributionChart
                  data={strokesDist}
                  color={strokeColor}
                  label="Strokes"
                  bins={10}
                  formatType="count"
                />
              </Tabs.Content>
              <Tabs.Content value="rest">
                <DistributionChart
                  data={restDist}
                  color={restColor}
                  label="Rest (s)"
                  bins={8}
                  formatType="duration"
                />
              </Tabs.Content>
            </Tabs.Root>
          </div>
        </Card>

        {/* Lengths table */}
        <Card className="mt-4">
          <CardHeader><CardTitle>All Lengths</CardTitle></CardHeader>
          <LengthsTable
            lengths={lengths}
            strokeColors={uiTokens.strokeTokens}
            unitSystem={unitSystem}
            highlightRange={highlightRange}
          />
        </Card>

        {/* Coaching */}
        {coaching && (coaching.primaryLever || coaching.summary) && (
          <CoachingCard coaching={coaching} scoreThresholds={scoreThresholds} />
        )}

        {/* Next Workout */}
        {workout && <WorkoutCard workout={workout} />}
      </div>
    </div>
  );
}

// ── WorkoutCard ────────────────────────────────────────────────────────────────

const INTENSITY_COLOR: Record<string, string> = {
  easy:     "text-success",
  moderate: "text-warning",
  hard:     "text-error",
};

function WorkoutCard({ workout }: { workout: WorkoutPlan }) {
  const [copied, setCopied] = useState(false);

  function copyMarkdown() {
    navigator.clipboard.writeText(workout.markdown).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    });
  }

  const distM = workout.totalDistanceM;
  const distDisplay = distM >= 1000
    ? `${(distM / 1000).toFixed(1)} km`
    : `${distM.toFixed(0)} m`;

  return (
    <Card className="mt-4 border-success/20">
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle>Next Workout</CardTitle>
          <button
            onClick={copyMarkdown}
            className="text-2xs text-text-muted border border-border rounded px-2 py-px hover:text-text-secondary hover:border-text-muted transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
            aria-label="Copy workout as Markdown"
          >
            {copied ? "Copied!" : "Copy Markdown"}
          </button>
        </div>
      </CardHeader>

      {/* Focus + metadata */}
      <p className="font-sans text-xs text-text-primary mb-2 leading-relaxed">{workout.focus}</p>
      <p className="text-2xs text-text-muted mb-3">
        {distDisplay} · ~{workout.estimatedDurationMinutes} min
        {workout.primaryStroke ? ` · ${workout.primaryStroke}` : ""}
      </p>

      {/* Set table */}
      {workout.sets.length > 0 && (
        <div className="overflow-x-auto mb-3">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-2xs text-text-muted uppercase tracking-wide border-b border-border">
                <th className="text-left pb-1 pr-3 font-medium">Set</th>
                <th className="text-left pb-1 pr-3 font-medium">Intensity</th>
                <th className="text-left pb-1 pr-3 font-medium">Rest</th>
                <th className="text-left pb-1 font-medium">Note</th>
              </tr>
            </thead>
            <tbody>
              {workout.sets.map((s, i) => {
                const setLabel = s.reps > 1
                  ? `${s.reps}×${s.distanceM.toFixed(0)} m`
                  : `${s.distanceM.toFixed(0)} m`;
                return (
                  <tr key={i} className="border-b border-border/40 last:border-0">
                    <td className="py-1 pr-3 font-mono tabular-nums text-text-secondary">
                      {setLabel}
                      {s.stroke && (
                        <span className="ml-1 text-text-muted">({s.stroke})</span>
                      )}
                    </td>
                    <td className={`py-1 pr-3 font-medium capitalize ${INTENSITY_COLOR[s.intensity] ?? "text-text-secondary"}`}>
                      {s.intensity}
                    </td>
                    <td className="py-1 pr-3 tabular-nums text-text-muted">
                      {s.restSeconds > 0 ? `${s.restSeconds.toFixed(0)}s` : "—"}
                    </td>
                    <td className="py-1 text-text-muted max-w-[12rem] truncate">
                      {s.targetHint ?? "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Rationale */}
      {workout.rationale && (
        <p className="font-sans text-2xs text-text-muted leading-relaxed border-t border-border/40 pt-2">
          {workout.rationale}
        </p>
      )}
    </Card>
  );
}

// ── CoachingCard ───────────────────────────────────────────────────────────────

interface CoachingCardProps {
  coaching: CoachingCritique;
  scoreThresholds?: ScoreDisplayThresholds;
}

function CoachingCard({ coaching }: CoachingCardProps) {
  const [signalsOpen, setSignalsOpen] = useState(false);
  const hasSignals = coaching.allLevers.length > 0;

  return (
    <Card className="mt-4 border-accent/30">
      <CardHeader><CardTitle>Coaching</CardTitle></CardHeader>
      <p className="font-sans text-xs mb-3 text-text-primary leading-relaxed">{coaching.summary}</p>

      {/* Primary lever */}
      {coaching.primaryLever && (
        <div className="rounded border border-accent/20 bg-accent/5 p-3 mb-3">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs font-medium text-accent">{coaching.primaryLever.displayName}</span>
            <span className="text-2xs bg-error/10 text-error px-2 py-px rounded">Active</span>
          </div>
          <p className="font-sans text-xs text-text-secondary leading-relaxed">
            {coaching.primaryLever.prescription}
          </p>
        </div>
      )}

      {/* Secondary lever */}
      {coaching.secondaryLever && (
        <div className="rounded border border-border p-3 mb-3">
          <div className="text-xs font-medium text-text-secondary mb-1">
            Also: {coaching.secondaryLever.displayName}
          </div>
          <p className="font-sans text-xs text-text-muted">{coaching.secondaryLever.prescription}</p>
        </div>
      )}

      {/* Collapsible all-levers score bars */}
      {hasSignals && (
        <div>
          <button
            onClick={() => setSignalsOpen((o) => !o)}
            className="flex items-center gap-1 text-2xs text-text-muted hover:text-text-secondary transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 mb-1"
            aria-expanded={signalsOpen}
          >
            <span>{signalsOpen ? "▾" : "▸"}</span>
            <AppTooltip content="Score 100 = significant issue detected" side="right">
              <span className="cursor-help">Coaching signals</span>
            </AppTooltip>
          </button>
          <div
            style={{
              display: "grid",
              gridTemplateRows: signalsOpen ? "1fr" : "0fr",
              transition: "grid-template-rows 200ms cubic-bezier(0.4,0,0.2,1)",
            }}
          >
            <div style={{ overflow: "hidden", minHeight: 0 }}>
              {coaching.allLevers.map((lv) => (
                <div key={lv.leverId} className="flex items-center justify-between py-1 text-xs border-b border-border/40">
                  <span className={lv.triggered ? "text-text-primary" : "text-text-muted"}>
                    {lv.displayName}
                  </span>
                  <div className="flex items-center gap-2">
                    <div className="w-16 h-1 rounded-full bg-surface-elevated overflow-hidden">
                      <div
                        className="h-full rounded-full"
                        style={{
                          width: `${lv.score * 100}%`,
                          backgroundColor: lv.triggered
                            ? "hsl(var(--error))"
                            : "hsl(var(--surface-elevated))",
                        }}
                      />
                    </div>
                    <span className="text-text-muted w-6 tabular-nums">
                      {lv.triggered ? (lv.score * 100).toFixed(0) : "—"}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </Card>
  );
}
