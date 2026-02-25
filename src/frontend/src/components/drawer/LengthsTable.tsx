"use client";
import { useState, useRef, useEffect } from "react";
import { Check } from "lucide-react";
import type { Length } from "@/lib/types";
import { formatPace, formatDuration, cn } from "@/lib/utils";
import { AppTooltip } from "@/components/ui/tooltip";

interface Props {
  lengths: Length[];
  /**
   * Stroke color tokens from config/ui/tokens.yaml via GET /config/ui-tokens.
   * Accepted as the full strokeTokens shape (color + extra fields) or the
   * minimal { color: string } shape — only the `color` key is accessed.
   */
  strokeColors: Record<string, { color: string }>;
  unitSystem?: "meters" | "yards";
  /** Inclusive length-number range to highlight and auto-scroll to (from set selection). */
  highlightRange?: [number, number];
}

/** Render a provenance record as a human-readable string. */
function provenanceText(prov: Record<string, unknown> | null | undefined): string | null {
  if (!prov || Object.keys(prov).length === 0) return null;
  return Object.entries(prov)
    .map(([k, v]) => `${k}: ${String(v)}`)
    .join(" | ");
}

function ProvenanceCell({
  children,
  prov,
  className,
}: {
  children: React.ReactNode;
  prov: Record<string, unknown> | null | undefined;
  className?: string;
}) {
  const text = provenanceText(prov);
  if (!text) return <td className={className}>{children}</td>;

  return (
    <AppTooltip content={text} side="left">
      <td className={cn(className, "cursor-help underline decoration-dotted decoration-text-muted/50")}>
        {children}
      </td>
    </AppTooltip>
  );
}

/**
 * Plain HTML table for the lengths list inside an activity detail view.
 *
 * Features:
 * - Active-only toggle
 * - Row highlight when a set chip is selected
 * - Auto-scroll to the first row of the highlighted set
 * - Left-border stroke-type color indicator on active rows
 * - HR column
 * - Provenance tooltips on SWOLF and Pace cells
 */
export function LengthsTable({
  lengths,
  strokeColors,
  unitSystem = "meters",
  highlightRange,
}: Props) {
  const [activeOnly, setActiveOnly] = useState(false);

  // Map of length_number → <tr> element for auto-scroll
  const rowRefs = useRef<Map<number, HTMLTableRowElement>>(new Map());

  // Scroll the table to the first row of the newly-selected set whenever
  // highlightRange changes (i.e. user clicked a set chip).
  useEffect(() => {
    if (highlightRange == null) return;
    const firstRow = rowRefs.current.get(highlightRange[0]);
    firstRow?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [highlightRange]);

  const data = activeOnly ? lengths.filter((l) => l.isActive) : lengths;

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between">
        <span className="text-xs text-text-secondary">{data.length} lengths</span>
        <button
          className={cn(
            "select-none text-xs px-2 py-px rounded border transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60",
            activeOnly
              ? "border-accent text-accent bg-accent/10"
              : "border-border text-text-muted hover:border-text-muted hover:text-text-secondary",
          )}
          onClick={() => setActiveOnly((v) => !v)}
          aria-label={activeOnly ? "Show all lengths" : "Show active lengths only"}
        >
          {activeOnly ? (
            <span className="flex items-center gap-1">Active only <Check size={10} aria-hidden="true" /></span>
          ) : (
            "Active only"
          )}
        </button>
      </div>

      <div className="overflow-auto max-h-64 rounded border border-border">
        <table className="w-full text-xs">
          <thead className="sticky top-0 bg-surface z-10">
            <tr>
              <th className="px-2 py-2 text-left font-medium text-text-secondary w-8">#</th>
              <th className="px-2 py-2 text-left font-medium text-text-secondary w-14">Type</th>
              <th className="px-2 py-2 text-left font-medium text-text-secondary w-14">Time</th>
              <th className="px-2 py-2 text-left font-medium text-text-secondary w-20">Pace</th>
              <th className="px-2 py-2 text-left font-medium text-text-secondary w-10">Str</th>
              <th className="px-2 py-2 text-left font-medium text-text-secondary w-14">SWOLF</th>
              <th className="px-2 py-2 text-left font-medium text-text-secondary w-10">HR</th>
            </tr>
          </thead>
          <tbody>
            {data.map((l) => {
              const inHighlight =
                highlightRange != null &&
                l.lengthNumber >= highlightRange[0] &&
                l.lengthNumber <= highlightRange[1];

              // Left-border color from stroke token
              const strokeColor = l.isActive
                ? (strokeColors[l.strokeType ?? "unknown"]?.color ?? "transparent")
                : "transparent";

              const baseClass = cn(
                "border-t border-border/50 transition-colors",
                inHighlight
                  ? "bg-accent/10"
                  : "hover:bg-surface-elevated/50",
                !l.isActive && !inHighlight && "opacity-50",
              );

              return (
                <tr
                  key={l.lengthId}
                  ref={(el) => {
                    if (el) rowRefs.current.set(l.lengthNumber, el);
                    else rowRefs.current.delete(l.lengthNumber);
                  }}
                  style={{ borderLeft: `var(--stroke-indicator-width) solid ${strokeColor}` }}
                  className={baseClass}
                >
                  <td className="px-2 py-1 text-text-muted tabular-nums">{l.lengthNumber}</td>
                  <td className="px-2 py-1">
                    {l.isActive ? (
                      <span className="text-xs font-medium" style={{ color: strokeColor }}>
                        {l.strokeType?.slice(0, 3).toUpperCase() ?? "?"}
                      </span>
                    ) : (
                      <span className="text-text-muted text-xs">rest</span>
                    )}
                  </td>
                  <td className="px-2 py-1 tabular-nums">
                    {l.timeSeconds ? formatDuration(l.timeSeconds) : "—"}
                  </td>

                  {/* Pace cell with provenance tooltip */}
                  <ProvenanceCell
                    prov={l.provenance}
                    className="px-2 py-1 tabular-nums"
                  >
                    {l.isActive && l.paceSecondsPer100M
                      ? formatPace(l.paceSecondsPer100M, unitSystem)
                      : "—"}
                  </ProvenanceCell>

                  <td className="px-2 py-1 tabular-nums">
                    {l.isActive && l.strokeCount != null ? l.strokeCount : "—"}
                  </td>

                  {/* SWOLF cell with provenance tooltip */}
                  <ProvenanceCell
                    prov={l.provenance}
                    className="px-2 py-1 tabular-nums"
                  >
                    {l.isActive && l.swolf != null ? l.swolf.toFixed(1) : "—"}
                  </ProvenanceCell>

                  <td className="px-2 py-1 tabular-nums text-text-muted">
                    {l.hrAvgBpm != null ? l.hrAvgBpm : "—"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
