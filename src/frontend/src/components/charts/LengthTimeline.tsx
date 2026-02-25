"use client";
import { useMemo, useCallback } from "react";
import {
  ComposedChart, Bar, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Cell, ReferenceLine, Brush,
} from "recharts";
import type { Length, Set } from "@/lib/types";
import { EmptyState } from "@/components/ui/empty-state";
import { TOOLTIP_STYLE, TOOLTIP_WRAPPER_STYLE, CHART_AXIS_FONT_SIZE } from "@/lib/chart-utils";
import { formatPace } from "@/lib/utils";

interface Props {
  lengths: Length[];
  strokeColors: Record<string, { color: string }>;
  unitSystem?: "meters" | "yards";
  /** Sets passed from ActivityDetail to draw vertical boundary markers. */
  sets?: Set[];
  /** Set color tokens for boundary line colors. */
  setTokens?: Record<string, { color: string }>;
}

export function LengthTimeline({
  lengths, strokeColors, unitSystem = "meters", sets = [], setTokens = {},
}: Props) {
  const data = useMemo(() => lengths.map((l) => ({
    n: l.lengthNumber,
    pace: l.isActive && l.paceSecondsPer100M ? l.paceSecondsPer100M : null,
    strokes: l.isActive ? (l.strokeCount ?? null) : null,
    rest: !l.isActive ? (l.timeSeconds ?? 0) : 0,
    swolf: l.isActive && l.swolf != null ? l.swolf : null,
    hr: l.hrAvgBpm ?? null,
    isActive: l.isActive,
    stroke: l.strokeType ?? "unknown",
  })), [lengths]);

  // Compute set boundary length-numbers (start of each set after the first)
  const setStartLengths = useMemo((): Array<{ n: number; color: string }> => {
    if (sets.length <= 1) return [];
    const sorted = [...sets].sort((a, b) => a.setNumber - b.setNumber);
    const result: Array<{ n: number; color: string }> = [];
    let cursor = 1;
    for (let i = 0; i < sorted.length; i++) {
      if (i > 0) {
        result.push({
          n: cursor,
          color: setTokens[sorted[i].label]?.color ?? "hsl(var(--border))",
        });
      }
      cursor += sorted[i].lengthCount;
    }
    return result;
  }, [sets, setTokens]);

  const paceTickFormatter = useCallback(
    (v: number) => v > 0 ? formatPace(v, unitSystem).split("/")[0] : "",
    [unitSystem],
  );

  const hasHR = data.some((d) => d.hr !== null);
  const hasActiveLengths = data.some((d) => d.isActive);

  // Phase 3b: all-rest guard — nothing to plot
  if (!hasActiveLengths && !hasHR) {
    return (
      <EmptyState
        icon="😴"
        title="All rest"
        description="No active lengths to plot."
        className="h-[260px]"
      />
    );
  }

  return (
    <ResponsiveContainer width="100%" height={260}>
      <ComposedChart data={data} margin={{ top: 8, right: hasHR ? 28 : 8, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="n" tick={{ fontSize: CHART_AXIS_FONT_SIZE }} tickLine={false} axisLine={false} />

        {/* Left: pace axis */}
        <YAxis
          yAxisId="pace"
          orientation="left"
          tick={{ fontSize: CHART_AXIS_FONT_SIZE }}
          tickLine={false}
          axisLine={false}
          tickFormatter={paceTickFormatter}
        />

        {/* Right: strokes axis — hidden when HR is shown (takes right side).
            Always provide a concrete width so Recharts inner-area math never produces NaN. */}
        <YAxis
          yAxisId="strokes"
          orientation="right"
          tick={{ fontSize: CHART_AXIS_FONT_SIZE }}
          tickLine={false}
          axisLine={false}
          width={hasHR ? 0 : 30}
          hide={hasHR}
        />

        {/* Right: HR axis — only shown when HR data present */}
        {hasHR && (
          <YAxis
            yAxisId="hr"
            orientation="right"
            tick={{ fontSize: CHART_AXIS_FONT_SIZE }}
            tickLine={false}
            axisLine={false}
            domain={["auto", "auto"]}
            padding={{ top: 10, bottom: 0 }}
            width={28}
          />
        )}

        <Tooltip
          contentStyle={TOOLTIP_STYLE}
          wrapperStyle={TOOLTIP_WRAPPER_STYLE}
          labelFormatter={(n) => {
            const d = data.find((p) => p.n === n);
            if (!d) return `Length ${n}`;
            if (!d.isActive) return `Length ${n} · Rest (${d.rest.toFixed(0)}s)`;
            const strokeName = d.stroke.charAt(0).toUpperCase() + d.stroke.slice(1);
            const swolfStr = d.swolf != null ? ` · SWOLF ${d.swolf.toFixed(1)}` : "";
            return `Length ${n} · ${strokeName}${swolfStr}`;
          }}
          formatter={(v: number, name: string) => {
            if (name === "pace") return [formatPace(v, unitSystem), "Pace"];
            if (name === "strokes") return [v, "Strokes"];
            if (name === "rest") return [`${v?.toFixed(0)}s`, "Rest"];
            if (name === "hr") return [`${Math.round(v)} bpm`, "HR"];
            return [v, name];
          }}
        />

        {/* Set boundary vertical reference lines */}
        {setStartLengths.map(({ n, color }) => (
          <ReferenceLine
            key={n}
            yAxisId="pace"
            x={n}
            stroke={color}
            strokeDasharray="4 2"
            strokeOpacity={0.5}
          />
        ))}

        {/* Pace bars colored by stroke type */}
        <Bar yAxisId="pace" dataKey="pace" radius={[2, 2, 0, 0]} maxBarSize={12} isAnimationActive={false}>
          {data.map((d) => (
            <Cell key={`cell-${d.n}`} fill={strokeColors[d.stroke]?.color ?? "hsl(var(--accent))"} opacity={d.isActive ? 1 : 0.3} />
          ))}
        </Bar>

        {/* Rest duration bars — on strokes axis so scale is sensible */}
        <Bar yAxisId="strokes" dataKey="rest" fill="hsl(var(--surface-elevated))" opacity={0.8} maxBarSize={8} radius={[2, 2, 0, 0]} isAnimationActive={false} />

        {/* Stroke count line — shown when no HR */}
        {!hasHR && (
          <Line
            yAxisId="strokes"
            type="monotone"
            dataKey="strokes"
            stroke="hsl(var(--success))"
            strokeWidth={1.5}
            dot={false}
            isAnimationActive={false}
            connectNulls
          />
        )}

        {/* HR overlay — shown when HR data present */}
        {hasHR && (
          <Line
            yAxisId="hr"
            type="monotone"
            dataKey="hr"
            stroke="hsl(var(--error))"
            strokeWidth={1.5}
            dot={false}
            isAnimationActive={false}
            connectNulls
          />
        )}

        <Brush
          dataKey="n"
          height={20}
          stroke="hsl(var(--surface-elevated))"
          fill="hsl(var(--surface))"
          travellerWidth={6}
        />
      </ComposedChart>
    </ResponsiveContainer>
  );
}
