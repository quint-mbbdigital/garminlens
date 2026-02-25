"use client";
import { ScatterChart, Scatter, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { TOOLTIP_STYLE, TOOLTIP_WRAPPER_STYLE, CHART_AXIS_FONT_SIZE, CHART_LABEL_STYLE } from "@/lib/chart-utils";
import type { Length } from "@/lib/types";
import { formatPace } from "@/lib/utils";
import { EmptyState } from "@/components/ui/empty-state";

interface Props {
  lengths: Length[];
  strokeColors: Record<string, { color: string }>;
  unitSystem?: "meters" | "yards";
}

export function EfficiencyFrontier({ lengths, strokeColors, unitSystem = "meters" }: Props) {
  const active = lengths.filter((l) => l.isActive && l.paceSecondsPer100M && l.strokeCount);

  // Phase 2b: empty state when no active lengths with pace+stroke data
  if (active.length === 0) {
    return (
      <EmptyState
        icon="📈"
        title="No pace data"
        description="Active lengths with pace and stroke count appear here."
        className="h-[220px]"
      />
    );
  }

  // Find Pareto-optimal points (lowest pace for each stroke count bucket)
  const paretoSet = new Set<number>();
  let minPace = Infinity;
  const sorted = [...active].sort((a, b) => (a.strokeCount ?? 0) - (b.strokeCount ?? 0));
  sorted.forEach((l, i) => {
    if ((l.paceSecondsPer100M ?? Infinity) < minPace) {
      minPace = l.paceSecondsPer100M!;
      paretoSet.add(i);
    }
  });

  const data = sorted.map((l, i) => ({
    x: l.strokeCount,
    y: l.paceSecondsPer100M,
    stroke: l.strokeType ?? "unknown",
    pareto: paretoSet.has(i),
  }));

  // Phase 3a: domain clamping — prevent axis collapse when all values identical
  const xValues = data.map((d) => d.x ?? 0);
  const yValues = data.map((d) => d.y ?? 0);
  const xMin = Math.min(...xValues);
  const xMax = Math.max(...xValues);
  const yMin = Math.min(...yValues);
  const yMax = Math.max(...yValues);
  const xDomain: [number, number] = [
    xMin === xMax ? xMin - 2 : xMin,
    xMax === xMin ? xMax + 2 : xMax,
  ];
  const yDomain: [number, number] = [
    yMin === yMax ? yMin - 10 : yMin,
    yMax === yMin ? yMax + 10 : yMax,
  ];

  return (
    <ResponsiveContainer width="100%" height={220}>
      <ScatterChart margin={{ top: 8, right: 16, bottom: 16, left: 0 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis
          dataKey="x"
          type="number"
          name="Strokes"
          domain={xDomain}
          tick={{ fontSize: CHART_AXIS_FONT_SIZE }}
          tickLine={false}
          axisLine={false}
          label={{ value: "Strokes/length", position: "insideBottom", offset: -4, ...CHART_LABEL_STYLE }}
        />
        <YAxis
          dataKey="y"
          name="Pace"
          domain={yDomain}
          tick={{ fontSize: CHART_AXIS_FONT_SIZE }}
          tickLine={false}
          axisLine={false}
          tickFormatter={(v) => v > 0 ? formatPace(v, unitSystem).split("/")[0] : ""}
          label={{ value: "Pace", angle: -90, position: "insideLeft", ...CHART_LABEL_STYLE }}
          reversed
        />
        <Tooltip
          contentStyle={TOOLTIP_STYLE}
          wrapperStyle={TOOLTIP_WRAPPER_STYLE}
          formatter={(v: number, name: string, item) => {
            if (name === "Pace") return [formatPace(v, unitSystem), name];
            if (name === "Strokes") {
              const stroke = (item.payload as { stroke?: string })?.stroke ?? "";
              return [v, stroke ? `${stroke.slice(0, 3).toUpperCase()} · Strokes` : name];
            }
            return [v, name];
          }}
        />
        <Scatter name="Sessions" data={data} isAnimationActive={false} shape={(props: unknown) => {
          const { cx, cy, payload } = props as { cx: number; cy: number; payload: { stroke: string; pareto: boolean } };
          const color = strokeColors[payload.stroke]?.color ?? "hsl(var(--accent))";
          return (
            <circle
              cx={cx} cy={cy}
              r={payload.pareto ? 5 : 3}
              fill={color}
              opacity={payload.pareto ? 1 : 0.5}
              stroke={payload.pareto ? "hsl(var(--text-primary))" : "none"}
              strokeWidth={payload.pareto ? 1 : 0}
            />
          );
        }} />
      </ScatterChart>
    </ResponsiveContainer>
  );
}
