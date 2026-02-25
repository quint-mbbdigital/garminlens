"use client";
import { useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import type { CoachingCritique, QualityDashboardResponse } from "@/lib/types";
import Link from "next/link";
import { Kbd } from "@/components/ui/kbd";
import { AppTooltip } from "@/components/ui/tooltip";

interface Props {
  coaching: CoachingCritique | null;
  latestActivityId: string | undefined;
  quality?: QualityDashboardResponse;
}

const SEVERITY_TEXT_CLASS: Record<string, string> = {
  high:   "text-error",
  medium: "text-warning",
  low:    "text-text-muted",
};

const SEVERITY_BG_CLASS: Record<string, string> = {
  high:   "bg-error",
  medium: "bg-warning",
  low:    "bg-text-muted",
};

export function AdviceLens({ coaching, latestActivityId, quality }: Props) {
  const [qualityOpen, setQualityOpen] = useState(false);

  return (
    <div className="flex flex-col gap-3">
      <h2 className="text-xs font-semibold uppercase tracking-widest text-text-primary">Focus</h2>

      {!coaching && (
        <div className="rounded border border-border bg-surface p-3 flex flex-col gap-2">
          <p className="text-xs text-text-secondary font-sans leading-relaxed">
            Ingest a session to unlock coaching analysis.
          </p>
          <p className="text-2xs text-text-muted font-sans">
            Use <Kbd>⌘K</Kbd> to open the command palette.
          </p>
        </div>
      )}

      {coaching && (
        <>
          {/* Summary */}
          <div className="rounded border border-border bg-surface p-3">
            <p className="font-sans text-xs leading-relaxed text-text-primary">{coaching.summary}</p>
          </div>

          {/* Primary lever */}
          {coaching.primaryLever && (
            <div className="rounded border border-accent/30 bg-accent/5 p-3">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-medium text-accent">{coaching.primaryLever.displayName}</span>
                <span className="text-xs bg-error/10 text-error px-2 py-px rounded">Active</span>
              </div>
              <p className="font-sans text-xs text-text-secondary leading-relaxed">
                {coaching.primaryLever.prescription}
              </p>
            </div>
          )}

          {/* Secondary lever */}
          {coaching.secondaryLever && (
            <div className="rounded border border-border p-3">
              <div className="text-xs font-medium text-text-secondary mb-1">
                Also: {coaching.secondaryLever.displayName}
              </div>
              <p className="font-sans text-xs text-text-muted">{coaching.secondaryLever.prescription}</p>
            </div>
          )}

          {/* All levers */}
          <div className="mt-2">
            <AppTooltip content="Score 100 = significant issue detected" side="right">
              <h3 className="font-sans text-xs text-text-muted mb-2 cursor-help inline-block">
                Coaching signals
              </h3>
            </AppTooltip>
            {coaching.allLevers.map((lv) => (
              <div key={lv.leverId} className="flex items-center justify-between py-1 text-xs border-b border-border/40">
                <span className={lv.triggered ? "text-text-primary" : "text-text-muted"}>{lv.displayName}</span>
                <div className="flex items-center gap-2">
                  <div className="w-16 h-1 rounded-full bg-surface-elevated overflow-hidden">
                    <div
                      className="h-full rounded-full"
                      style={{
                        width: `${lv.score * 100}%`,
                        backgroundColor: lv.triggered ? "hsl(var(--error))" : "hsl(var(--surface-elevated))",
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

          {latestActivityId && (
            <Link
              href={`/dashboard/activity/${latestActivityId}`}
              className="mt-2 text-xs text-accent hover:underline"
            >
              View full analysis &rarr;
            </Link>
          )}
        </>
      )}

      {/* Quality flags panel — collapsible */}
      {quality && quality.activitiesWithFlags > 0 && (
        <div className="mt-2 border-t border-border/40 pt-2">
          <button
            onClick={() => setQualityOpen((o) => !o)}
            className="flex items-center justify-between w-full text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
            aria-expanded={qualityOpen}
            aria-label={qualityOpen ? "Collapse data quality panel" : "Expand data quality panel"}
          >
            <span className="font-sans text-xs text-text-muted">
              Data quality
              <span className="ml-2 px-1 py-px rounded bg-warning/15 text-warning text-2xs font-medium">
                {quality.activitiesWithFlags} flagged
              </span>
            </span>
            {qualityOpen
              ? <ChevronUp size={12} className="text-text-muted flex-shrink-0" aria-hidden="true" />
              : <ChevronDown size={12} className="text-text-muted flex-shrink-0" aria-hidden="true" />
            }
          </button>

          {/* Grid-row trick for height animation without knowing exact height */}
          <div
            style={{
              display: "grid",
              gridTemplateRows: qualityOpen ? "1fr" : "0fr",
              transition: "grid-template-rows var(--duration-base, 200ms) var(--ease-standard, cubic-bezier(0.4,0,0.2,1))",
            }}
          >
            <div style={{ overflow: "hidden", minHeight: 0 }}>
              <div className="mt-2 flex flex-col gap-1">
                <p className="text-2xs text-text-muted mb-1">
                  {quality.activitiesWithFlags} of {quality.totalActivities} sessions have quality flags.
                </p>
                {quality.flagSummaries.map((fs) => {
                  const sev = fs.severity ?? "medium";
                  const textClass = SEVERITY_TEXT_CLASS[sev] ?? "text-text-muted";
                  const dotClass  = SEVERITY_BG_CLASS[sev] ?? "bg-text-muted";
                  return (
                    <div
                      key={fs.flag}
                      className="flex items-center justify-between py-px"
                      title={`Activities: ${fs.activityIds.join(", ")}`}
                    >
                      <div className="flex items-center gap-1.5 min-w-0">
                        <span className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${dotClass}`} aria-hidden="true" />
                        <span className={`text-xs font-mono truncate ${textClass}`}>
                          {fs.flag.replace(/_/g, " ")}
                        </span>
                      </div>
                      <span className="text-2xs text-text-muted tabular-nums ml-2 flex-shrink-0">
                        ×{fs.count}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
