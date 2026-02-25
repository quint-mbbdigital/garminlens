"use client";
import Link from "next/link";
import { Trophy } from "lucide-react";
import type { ExperimentWeekRow, PRRecord, ScoreDisplayThresholds } from "@/lib/types";
import { shortDate, formatPace, formatDistance } from "@/lib/utils";
import { ScoreBar } from "@/components/ui/score-bar";
import { EmptyState } from "@/components/ui/empty-state";

interface Props {
  weeks: ExperimentWeekRow[];
  prs: Record<string, PRRecord>;
  selectedWeek?: string | null;
  onSelectWeek?: (weekStart: string) => void;
  /** Score bar color thresholds from GET /config/defaults. Defaults preserve backward compat. */
  scoreThresholds?: ScoreDisplayThresholds;
}

/** Format a PR value based on its unit string. */
function formatPRValue(value: number, unit: string): string {
  if (unit.includes("seconds/100")) return formatPace(value).split("/")[0];
  if (unit === "m")                  return formatDistance(value);
  return value.toFixed(1);
}

export function ExperimentRows({
  weeks, prs, selectedWeek, onSelectWeek,
  scoreThresholds = { good: 80, ok: 50 },
}: Props) {
  // Show ALL PRs, sorted: current-session PRs first, then by date descending.
  const allPRs = Object.entries(prs).sort(([, a], [, b]) => {
    if (a.isCurrent !== b.isCurrent) return a.isCurrent ? -1 : 1;
    return b.date.localeCompare(a.date);
  });

  return (
    <div className="flex flex-col gap-1">
      <h2 className="text-xs font-semibold uppercase tracking-widest text-text-primary mb-2">
        Progress
      </h2>

      {weeks.length === 0 && (
        <EmptyState
          icon="📊"
          title="No progress data yet"
          description="Complete a session to see weekly progress."
        />
      )}

      {weeks.map((week) => {
        const hasData   = week.sessions > 0;
        const isSelected = selectedWeek === week.weekStart;
        const isCurrent  = week.isCurrentWeek;

        return (
          <button
            key={week.weekNumber}
            onClick={() => onSelectWeek?.(week.weekStart)}
            className={`w-full text-left rounded p-2 text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 ${
              isCurrent
                ? "bg-accent/20 border border-accent/50"
                : isSelected
                ? "bg-surface-elevated border border-border"
                : "border border-transparent hover:bg-surface-elevated"
            }`}
          >
            <div className="flex items-center justify-between mb-1">
              <span className={isCurrent ? "text-accent font-semibold" : "text-text-secondary"}>
                {isCurrent ? "This week" : shortDate(week.weekStart)}
              </span>
              <span className="text-text-muted">
                {week.sessions} session{week.sessions !== 1 ? "s" : ""}
              </span>
            </div>

            {/* Score bar — only shown when score is a real computed value (not null/undefined) */}
            {hasData && week.score != null && (
              <ScoreBar
                score={week.score}
                thresholds={scoreThresholds}
                showValue
              />
            )}

            {hasData && (
              <div className="mt-1 flex gap-2 text-text-muted">
                {week.metrics["median_swolf"] != null && (
                  <span>SWOLF {week.metrics["median_swolf"]?.toFixed(1)}</span>
                )}
                {week.targetsMet.length > 0 && (
                  <span className="text-success">{week.targetsMet.length} targets met</span>
                )}
              </div>
            )}
          </button>
        );
      })}

      {/* Personal Records — shows ALL time PRs, current-session ones badged */}
      <div className="mt-4">
        <h2 className="text-xs font-semibold uppercase tracking-widest text-text-primary mb-2">
          Records
        </h2>
        <div className="flex flex-col gap-0.5">
          {allPRs.length === 0 && (
            <EmptyState
              icon="🏆"
              title="No records yet"
              description="Personal records appear after your first session."
            />
          )}
          {allPRs.map(([mid, pr]) => (
            <Link
              key={mid}
              href={`/dashboard/activity/${pr.activityId}`}
              className="flex items-center justify-between text-xs py-2 px-1 border-b border-border/40 hover:bg-surface-elevated rounded transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
            >
              <div className="flex items-center gap-2 min-w-0">
                <span className="text-text-secondary truncate">{pr.displayName}</span>
                {pr.isCurrent && (
                  <span className="flex-shrink-0 text-3xs bg-success/15 text-success px-1 rounded">
                    Latest
                  </span>
                )}
              </div>
              <div className="flex items-center gap-2 flex-shrink-0">
                <Trophy size={10} className="text-success" aria-hidden="true" />
                <span className="text-success font-semibold tabular-nums">
                  {formatPRValue(pr.value, pr.unit)}
                </span>
                <span className="text-text-muted">{shortDate(pr.date)}</span>
              </div>
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}
