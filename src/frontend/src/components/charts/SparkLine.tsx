"use client";
import { LineChart, Line, ResponsiveContainer, Tooltip } from "recharts";
import { TOOLTIP_STYLE, TOOLTIP_WRAPPER_STYLE } from "@/lib/chart-utils";

interface Props {
  data: (number | null)[];
  color?: string;
  height?: number;
  /** Metric label shown alongside the value in the tooltip (e.g. "SWOLF"). */
  label?: string;
}

export function SparkLine({ data, color = "hsl(var(--accent))", height = 32, label }: Props) {
  // Phase 3c: stable placeholder div instead of blank Recharts canvas
  const hasData = data.some((v) => v != null);
  if (!hasData) return <div style={{ height }} />;

  const points = data.map((v, i) => ({ i, v }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={points} margin={{ top: 2, right: 2, bottom: 2, left: 2 }}>
        <Line
          type="monotone"
          dataKey="v"
          stroke={color}
          strokeWidth={1.5}
          dot={false}
          isAnimationActive={false}
          connectNulls
        />
        <Tooltip
          contentStyle={TOOLTIP_STYLE}
          wrapperStyle={TOOLTIP_WRAPPER_STYLE}
          formatter={(v: number) => [v?.toFixed(1), label ?? ""]}
          labelFormatter={() => ""}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
