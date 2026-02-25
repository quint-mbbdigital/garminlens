import { cn } from "@/lib/utils";
import type { ScoreDisplayThresholds } from "@/lib/types";

interface Props {
  score: number;
  thresholds: ScoreDisplayThresholds;
  showValue?: boolean;
  /** Tailwind class for bar width. Default: "flex-1" */
  barWidth?: string;
  /** Tailwind class for bar height. Default: "h-1" */
  barHeight?: string;
  className?: string;
}

export function scoreBarColor(score: number, thresholds: ScoreDisplayThresholds): string {
  if (score >= thresholds.good) return "hsl(var(--success))";
  if (score >= thresholds.ok)   return "hsl(var(--warning))";
  return "hsl(var(--error))";
}

/**
 * Reusable score bar: colored fill + optional value label.
 * Applies Math.min(100, score) guard — single source of truth.
 */
export function ScoreBar({
  score, thresholds, showValue = false,
  barWidth = "flex-1", barHeight = "h-1", className,
}: Props) {
  const clamped = Math.min(100, score);
  const color   = scoreBarColor(score, thresholds);

  return (
    <div className={cn("flex items-center gap-2", className)}>
      <div className={cn("rounded-full bg-surface-elevated overflow-hidden", barWidth, barHeight)}>
        <div
          className="h-full rounded-full"
          style={{
            width: `${clamped}%`,
            backgroundColor: color,
            transition: "width var(--duration-base, 200ms) var(--ease-standard, cubic-bezier(0.4,0,0.2,1))",
          }}
        />
      </div>
      {showValue && (
        <span className="tabular-nums text-xs w-8 text-right" style={{ color }}>
          {score.toFixed(0)}
        </span>
      )}
    </div>
  );
}
