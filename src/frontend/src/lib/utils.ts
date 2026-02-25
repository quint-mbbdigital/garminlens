import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/** Format seconds/100m as "M:SS/100m" */
export function formatPace(secondsPer100m: number, unit = "meters"): string {
  if (!isFinite(secondsPer100m) || secondsPer100m <= 0) return "--:--";
  const total = Math.round(secondsPer100m);
  const min = Math.floor(total / 60);
  const sec = total % 60;
  const suffix = unit === "yards" ? "/100y" : "/100m";
  return `${min}:${sec.toString().padStart(2, "0")}${suffix}`;
}

/** Format seconds as "M:SS" or "H:MM:SS" */
export function formatDuration(seconds: number): string {
  if (!isFinite(seconds) || seconds < 0) return "--:--";
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = Math.floor(seconds % 60);
  if (h > 0) return `${h}:${m.toString().padStart(2, "0")}:${s.toString().padStart(2, "0")}`;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

/** Format meters as "1,500m" */
export function formatDistance(meters: number, unit = "meters"): string {
  if (unit === "yards") {
    return `${Math.round(meters / 0.9144).toLocaleString()}y`;
  }
  return `${Math.round(meters).toLocaleString()}m`;
}

/** Get color for a stroke type from tokens */
export function getStrokeColor(strokeType: string | undefined, tokens: Record<string, { color: string }> | undefined): string {
  if (!strokeType || !tokens) return "#6b7280";
  return tokens[strokeType]?.color ?? "#6b7280";
}

/** Get label color for a set type */
export function getSetColor(label: string, setTokens: Record<string, { color: string }> | undefined): string {
  if (!setTokens) return "#6b7280";
  return setTokens[label]?.color ?? "#6b7280";
}

/** Format a delta value with sign and colour hint */
export function formatDelta(delta: number | null | undefined, higherIsBetter: boolean | null): { text: string; positive: boolean } {
  if (delta === undefined || delta === null) return { text: "—", positive: false };
  const sign = delta >= 0 ? "+" : "";
  const text = `${sign}${delta.toFixed(1)}`;
  const positive = higherIsBetter === true ? delta > 0 : higherIsBetter === false ? delta < 0 : false;
  return { text, positive };
}

/** Parse an ISO date string to a short label "Feb 20" */
export function shortDate(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}
