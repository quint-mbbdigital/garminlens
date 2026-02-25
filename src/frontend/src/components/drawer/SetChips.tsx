import type { Set } from "@/lib/types";
import { formatPace, formatDistance } from "@/lib/utils";

interface Props {
  sets: Set[];
  setTokens: Record<string, { color: string; displayName: string; short: string }>;
  unitSystem?: "meters" | "yards";
  /** Called when a chip is clicked; click the same set again to deselect. */
  onSelect?: (setNumber: number) => void;
  /** Highlighted set number (controlled by parent). */
  selectedSet?: number | null;
}

/**
 * Set summary chips. Clicking a chip highlights that set's lengths in the table.
 * Shows: distance, avg pace, avg SWOLF (when available).
 */
export function SetChips({ sets, setTokens, unitSystem = "meters", onSelect, selectedSet }: Props) {
  return (
    <div className="flex flex-wrap gap-2">
      {sets.map((s) => {
        const token = setTokens[s.label];
        const color = token?.color ?? "hsl(var(--text-muted))";
        const paceStr = s.avgPace ? formatPace(s.avgPace, unitSystem) : "—";
        const isSelected = selectedSet === s.setNumber;

        return (
          <button
            key={s.setId}
            onClick={() => onSelect?.(s.setNumber)}
            className={`select-none flex items-center gap-1 rounded border px-2 py-1 text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60 ${
              isSelected
                ? "bg-accent/10 border-accent/50"
                : "hover:bg-surface-elevated"
            }`}
            style={isSelected ? undefined : { borderColor: color + "44" }}
            title={
              `${token?.displayName ?? s.label}: ` +
              `${s.lengthCount} lengths · ` +
              `${formatDistance(s.totalDistanceM, unitSystem)} · ` +
              `${paceStr}` +
              (s.avgSwolf ? ` · SWOLF ${s.avgSwolf.toFixed(1)}` : "") +
              (s.restSeconds > 0 ? ` · ${s.restSeconds.toFixed(0)}s rest` : "")
            }
          >
            <span
              className="h-2 w-2 rounded-full flex-shrink-0"
              style={{ backgroundColor: color }}
            />
            <span className="font-medium" style={{ color }}>
              {token?.short ?? s.label.slice(0, 2).toUpperCase()}
            </span>
            <span className="text-text-muted">
              {formatDistance(s.totalDistanceM, unitSystem)} · {paceStr}
            </span>
            {s.avgSwolf != null && (
              <span className="text-text-muted opacity-60">· {s.avgSwolf.toFixed(1)}</span>
            )}
          </button>
        );
      })}
    </div>
  );
}
