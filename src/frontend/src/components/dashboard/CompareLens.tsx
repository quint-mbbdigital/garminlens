"use client";
import { useEffect, useState } from "react";
import type { CompareResponse } from "@/lib/types";
import { api } from "@/lib/api";
import { formatPace, formatDistance } from "@/lib/utils";
import { Kbd } from "@/components/ui/kbd";

interface Props {
  idA: string | null;
  idB: string | null;
}

function formatMetricValue(value: number | null | undefined, unit: string): string {
  if (value == null) return "—";
  if (unit.includes("seconds/100")) return formatPace(value).split("/")[0];
  if (unit === "m") return formatDistance(value);
  return value.toFixed(1);
}

export function CompareLens({ idA, idB }: Props) {
  const [data, setData] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!idA || !idB) {
      setData(null);
      setError(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);

    api.compareActivities(idA, idB)
      .then((result) => {
        if (!cancelled) {
          setData(result);
          setLoading(false);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Compare failed");
          setLoading(false);
        }
      });

    return () => { cancelled = true; };
  }, [idA, idB]);

  // Empty / partial state — show slot affordance
  if (!idA || !idB) {
    return (
      <div className="flex flex-col gap-3">
        <p className="text-2xs text-text-muted">
          Press <Kbd>D</Kbd> then click{" "}
          <strong className="text-text-secondary font-medium">A</strong> and{" "}
          <strong className="text-text-secondary font-medium">B</strong> buttons on two sessions.
        </p>
        <div className="grid grid-cols-2 gap-2">
          <div className={`rounded border-2 border-dashed p-4 flex flex-col items-center gap-1 ${idA ? "border-accent/60 bg-accent/5" : "border-border"}`}>
            <span className={`text-sm font-bold ${idA ? "text-accent" : "text-text-muted"}`}>A</span>
            <span className="text-2xs text-text-muted">{idA ? "selected" : "pick a session"}</span>
          </div>
          <div className={`rounded border-2 border-dashed p-4 flex flex-col items-center gap-1 ${idB ? "border-text-secondary/60 bg-surface-elevated" : "border-border"}`}>
            <span className={`text-sm font-bold ${idB ? "text-text-primary" : "text-text-muted"}`}>B</span>
            <span className="text-2xs text-text-muted">{idB ? "selected" : "pick a session"}</span>
          </div>
        </div>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-32 text-xs text-text-muted">
        Loading…
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-32 text-xs text-error">
        {error}
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="flex flex-col gap-2">
      {/* Session headers */}
      <div className="grid grid-cols-[1fr_auto_auto] gap-x-2 text-2xs font-medium text-text-muted pb-1 border-b border-border">
        <span>Metric</span>
        <span className="text-right w-16 text-accent">{data.headerA}</span>
        <span className="text-right w-16">{data.headerB}</span>
      </div>

      {/* Diff rows */}
      <div className="flex flex-col gap-0.5 overflow-y-auto">
        {data.diffs.map((d) => {
          const deltaColorClass = d.improved === true
            ? "text-success"
            : d.improved === false
            ? "text-error"
            : "text-text-muted";
          const deltaStr = d.delta == null
            ? ""
            : (d.delta >= 0 ? "+" : "") + d.delta.toFixed(1);

          return (
            <div
              key={d.metricId}
              className="grid grid-cols-[1fr_auto_auto_auto] gap-x-2 text-xs py-1 border-b border-border/40 items-center"
            >
              <span className="text-text-secondary truncate">{d.displayName}</span>
              <span className="tabular-nums text-accent text-right w-16">
                {formatMetricValue(d.valueA, d.unit)}
              </span>
              <span className="tabular-nums text-text-primary text-right w-16">
                {formatMetricValue(d.valueB, d.unit)}
              </span>
              <span className={`tabular-nums text-right w-10 font-medium ${deltaColorClass}`}>
                {deltaStr}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
