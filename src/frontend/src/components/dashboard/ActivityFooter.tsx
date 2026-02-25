"use client";
import Link from "next/link";
import type { Activity } from "@/lib/types";
import { useUIStore } from "@/lib/store";
import { formatDistance } from "@/lib/utils";

interface Props {
  activities: Activity[];
  currentActivityId?: string;
  /** When provided, chip clicks call onNavigate(id) instead of router.push (drawer mode). */
  onNavigate?: (activityId: string) => void;
}

export function ActivityFooter({ activities, currentActivityId, onNavigate }: Props) {
  const { unitSystem } = useUIStore();

  return (
    <footer className="border-t border-border bg-surface px-4 py-2 flex-shrink-0">
      <div className="flex items-center gap-2 overflow-x-auto">
        {activities.slice(0, 20).map((a) => {
          const isCurrent = a.activityId === currentActivityId;
          const label = new Date(a.startTs).toLocaleDateString("en-US", { month: "short", day: "numeric" });
          const dist = formatDistance(a.distanceM ?? 0, unitSystem);
          const chipClass = `flex-shrink-0 flex items-center gap-2 rounded border px-2 py-1 text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 ${
            isCurrent
              ? "border-accent bg-accent/10 text-accent"
              : "border-border hover:bg-surface-elevated"
          }`;

          if (onNavigate) {
            return (
              <button
                key={a.activityId}
                onClick={() => onNavigate(a.activityId)}
                className={chipClass}
                title={`${a.startTs?.slice(0, 10)} — ${dist}`}
              >
                <span className={isCurrent ? "text-accent" : "text-text-secondary"}>{label}</span>
                <span className="text-text-primary">{dist}</span>
              </button>
            );
          }

          return (
            <Link
              key={a.activityId}
              href={`/dashboard/activity/${a.activityId}`}
              className={chipClass}
              title={`${a.startTs?.slice(0, 10)} — ${dist}`}
            >
              <span className={isCurrent ? "text-accent" : "text-text-secondary"}>{label}</span>
              <span className="text-text-primary">{dist}</span>
            </Link>
          );
        })}
      </div>
    </footer>
  );
}
