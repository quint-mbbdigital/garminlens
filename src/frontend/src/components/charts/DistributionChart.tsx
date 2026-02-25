"use client";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { TOOLTIP_STYLE, TOOLTIP_WRAPPER_STYLE, CHART_AXIS_FONT_SIZE } from "@/lib/chart-utils";
import { formatPace, formatDuration } from "@/lib/utils";

interface Props {
  data: number[];
  color: string;
  label: string;
  bins?: number;
  formatType?: "pace" | "count" | "duration";
}

interface Bin {
  start: number;
  end: number;
  count: number;
  label: string;
}

function buildBins(values: number[], binCount: number, formatType: "pace" | "count" | "duration"): Bin[] {
  if (values.length === 0) return [];

  const min = Math.min(...values);
  const max = Math.max(...values);

  // Handle single-value data
  if (min === max) {
    const fmt = formatType === "pace"
      ? formatPace(min).split("/")[0]
      : formatType === "duration"
      ? formatDuration(min)
      : min.toFixed(0);
    return [{ start: min, end: max, count: values.length, label: fmt }];
  }

  const binWidth = (max - min) / binCount;
  const bins: Bin[] = Array.from({ length: binCount }, (_, i) => {
    const start = min + i * binWidth;
    const end = start + binWidth;
    const fmt = formatType === "pace"
      ? formatPace(start).split("/")[0]
      : formatType === "duration"
      ? formatDuration(start)
      : start.toFixed(0);
    return { start, end, count: 0, label: fmt };
  });

  for (const v of values) {
    // Clamp max value to last bin
    const idx = Math.min(
      Math.floor((v - min) / binWidth),
      binCount - 1,
    );
    if (idx >= 0) bins[idx].count++;
  }

  return bins;
}

function formatTick(formatType: "pace" | "count" | "duration", value: number): string {
  if (formatType === "pace") return formatPace(value).split("/")[0];
  if (formatType === "duration") return formatDuration(value);
  return value.toFixed(0);
}

export function DistributionChart({ data, color, label, bins = 12, formatType = "count" }: Props) {
  const nonNull = data.filter((v) => v != null && isFinite(v));

  if (nonNull.length === 0) {
    return (
      <div className="flex items-center justify-center py-8 text-xs text-text-muted">
        No data
      </div>
    );
  }

  const binData = buildBins(nonNull, bins, formatType);

  return (
    <ResponsiveContainer width="100%" height={100}>
      <BarChart data={binData} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
        <XAxis
          dataKey="start"
          tick={{ fontSize: CHART_AXIS_FONT_SIZE }}
          tickLine={false}
          axisLine={false}
          tickFormatter={(v) => formatTick(formatType, v)}
          interval="preserveStartEnd"
        />
        <YAxis
          tick={{ fontSize: CHART_AXIS_FONT_SIZE }}
          tickLine={false}
          axisLine={false}
          allowDecimals={false}
          width={20}
        />
        <Tooltip
          contentStyle={TOOLTIP_STYLE}
          wrapperStyle={TOOLTIP_WRAPPER_STYLE}
          labelFormatter={(v) => formatTick(formatType, v as number)}
          formatter={(count: number) => [count, label]}
        />
        <Bar dataKey="count" radius={[2, 2, 0, 0]} maxBarSize={20} isAnimationActive={false}>
          {binData.map((bin) => (
            <Cell key={`bin-${bin.start}`} fill={color} fillOpacity={0.8} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
