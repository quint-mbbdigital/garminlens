"use client";
import { useEffect, useCallback, useMemo } from "react";
import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { Activity } from "@/lib/types";

interface Props {
  activities: Activity[];
  currentActivityId?: string;
  /** When provided, chips call onNavigate(id) instead of router.push — for drawer mode. */
  onNavigate?: (activityId: string) => void;
}

/**
 * Compact horizontal session picker at the top of the activity detail view.
 * Shows up to 20 recent sessions as small clickable chips.
 * Supports J/K keyboard navigation between sessions.
 */
export function ActivityNav({ activities, currentActivityId, onNavigate }: Props) {
  const router = useRouter();

  // Memoize distance labels — only recomputed when activities list changes
  const distLabels = useMemo(
    () => new Map(
      activities.slice(0, 20).map((a) => [
        a.activityId,
        a.distanceM ? `${(a.distanceM / 1000).toFixed(1)}k` : "",
      ])
    ),
    [activities],
  );

  // J/K keyboard navigation between sessions on the detail page
  const handleKeyDown = useCallback((e: KeyboardEvent) => {
    const tag = (document.activeElement as HTMLElement | null)?.tagName ?? "";
    const isEditable = ["INPUT", "TEXTAREA"].includes(tag) ||
      (document.activeElement as HTMLElement | null)?.isContentEditable;
    if (isEditable) return;

    const currentIdx = activities.findIndex((a) => a.activityId === currentActivityId);
    if (currentIdx === -1) return;

    let targetIdx: number | null = null;
    if (e.key === "j" || e.key === "J") targetIdx = Math.min(currentIdx + 1, activities.length - 1);
    if (e.key === "k" || e.key === "K") targetIdx = Math.max(currentIdx - 1, 0);

    if (targetIdx !== null && targetIdx !== currentIdx) {
      const targetId = activities[targetIdx].activityId;
      if (onNavigate) {
        onNavigate(targetId);
      } else {
        router.push(`/dashboard/activity/${targetId}`);
      }
    }
  }, [activities, currentActivityId, onNavigate, router]);

  useEffect(() => {
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [handleKeyDown]);

  return (
    <div className="flex-shrink-0 border-b border-border bg-surface px-3 py-2">
      <div
        className="flex items-center gap-1 overflow-x-auto"
        style={{ scrollbarWidth: "none", msOverflowStyle: "none" } as React.CSSProperties}
      >
        {/* Back link — only shown when not in drawer mode */}
        {!onNavigate && (
          <Link
            href="/dashboard"
            className="flex-shrink-0 flex items-center gap-1 text-xs text-text-muted hover:text-text-secondary pr-2 mr-0.5 border-r border-border whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
            aria-label="Back to all sessions"
          >
            <ArrowLeft size={14} aria-hidden="true" /> All
          </Link>
        )}

        {/* Session chips */}
        {activities.slice(0, 20).map((a) => {
          const isCurrent = a.activityId === currentActivityId;
          const dateLabel = new Date(a.startTs).toLocaleDateString("en-US", {
            month: "short",
            day: "numeric",
          });
          const dist = distLabels.get(a.activityId) ?? "";

          const chipContent = (
            <>
              <span>{dateLabel}</span>
              {dist && (
                <span className={isCurrent ? "text-accent/70" : "text-text-muted/60"}>{dist}</span>
              )}
            </>
          );

          const chipClass = `flex-shrink-0 flex items-center gap-1 rounded border px-2 py-px text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 ${
            isCurrent
              ? "border-accent bg-accent/10 text-accent font-medium"
              : "border-transparent text-text-muted hover:border-border hover:bg-surface-elevated hover:text-text-secondary"
          }`;

          if (onNavigate) {
            return (
              <button
                key={a.activityId}
                onClick={() => onNavigate(a.activityId)}
                className={chipClass}
              >
                {chipContent}
              </button>
            );
          }

          return (
            <Link
              key={a.activityId}
              href={`/dashboard/activity/${a.activityId}`}
              className={chipClass}
            >
              {chipContent}
            </Link>
          );
        })}
      </div>
    </div>
  );
}
