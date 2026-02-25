import { api } from "@/lib/api";
import { notFound } from "next/navigation";
import Link from "next/link";
import { PrintButton } from "./PrintButton";

export const dynamic = "force-dynamic";

interface Props { params: Promise<{ id: string }> }

/** Format pace seconds-per-100m → "M:SS /100m" */
function fmtPace(s: number): string {
  const mins = Math.floor(s / 60);
  const secs = Math.round(s % 60);
  return `${mins}:${String(secs).padStart(2, "0")} /100m`;
}

function fmtDist(m: number): string {
  return m >= 1000 ? `${(m / 1000).toFixed(1)} km` : `${m.toFixed(0)} m`;
}

function fmtDuration(s: number): string {
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = Math.round(s % 60);
  if (h > 0) return `${h}h ${m}m`;
  return `${m}m ${String(sec).padStart(2, "0")}s`;
}

function fmtMetricValue(value: number, unit: string): string {
  if (unit === "" || unit === "s/100m") return fmtPace(value);
  if (unit === "r") return value.toFixed(3);
  if (unit === "score" || unit === "score_100") return value.toFixed(1);
  if (unit === "m") return fmtDist(value);
  if (unit === "s") return fmtDuration(value);
  if (unit === "bpm" || unit === "spl") return value.toFixed(0);
  return `${value.toFixed(2)} ${unit}`.trim();
}

export default async function SessionReportPage({ params }: Props) {
  const { id } = await params;
  let report;
  try {
    report = await api.getSessionReport(id);
  } catch {
    notFound();
  }

  const { activity, metrics, lengths, coaching, generatedAt } = report;
  const activeLengths = lengths.filter((l) => l.isActive);
  const dateStr = new Date(activity.startTs).toLocaleDateString("en-US", {
    weekday: "long", year: "numeric", month: "long", day: "numeric",
  });

  return (
    <div className="print-page max-w-3xl mx-auto p-6 font-sans text-sm text-text-primary bg-background min-h-screen">

      {/* Action bar — hidden on print */}
      <div className="no-print flex items-center gap-3 mb-6">
        <Link
          href={`/dashboard/activity/${id}`}
          className="text-xs text-text-muted hover:text-text-secondary border border-border rounded px-3 py-1 transition-colors"
        >
          ← Back
        </Link>
        <PrintButton />
      </div>

      {/* Report header */}
      <header className="border-b border-border pb-4 mb-5">
        <h1 className="text-lg font-bold leading-tight">
          GarminLens Session Report
        </h1>
        <p className="text-text-secondary text-xs mt-1">{dateStr}</p>
        <div className="flex gap-6 mt-3 text-sm">
          <div>
            <span className="text-text-muted text-2xs uppercase tracking-wide block">Distance</span>
            <span className="font-semibold tabular-nums">
              {activity.distanceM != null ? fmtDist(activity.distanceM) : "—"}
            </span>
          </div>
          <div>
            <span className="text-text-muted text-2xs uppercase tracking-wide block">Duration</span>
            <span className="font-semibold tabular-nums">
              {activity.durationSeconds != null ? fmtDuration(activity.durationSeconds) : "—"}
            </span>
          </div>
          <div>
            <span className="text-text-muted text-2xs uppercase tracking-wide block">Active lengths</span>
            <span className="font-semibold tabular-nums">{activeLengths.length}</span>
          </div>
        </div>
      </header>

      {/* Key metrics grid */}
      {metrics.length > 0 && (
        <section className="mb-5">
          <h2 className="text-xs font-semibold uppercase tracking-widest text-text-secondary mb-2">
            Session Metrics
          </h2>
          <div className="grid grid-cols-3 gap-2">
            {metrics.map((m) => (
              <div key={m.metricId} className="border border-border rounded p-2">
                <div className="text-2xs text-text-muted mb-0.5">{m.displayName}</div>
                <div className="font-mono font-semibold tabular-nums text-sm">
                  {m.value != null ? fmtMetricValue(m.value, m.unit) : "—"}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Coaching summary */}
      {coaching && (
        <section className="mb-5 border border-border rounded p-3 bg-surface">
          <h2 className="text-xs font-semibold uppercase tracking-widest text-text-secondary mb-2">
            Coaching
          </h2>
          <p className="font-sans text-xs leading-relaxed text-text-primary mb-2">
            {coaching.summary}
          </p>
          {coaching.primaryLever && (
            <div className="rounded border border-accent/20 bg-accent/5 p-2 mb-2">
              <div className="text-xs font-medium text-accent mb-0.5">
                {coaching.primaryLever.displayName}
              </div>
              <p className="font-sans text-xs text-text-secondary leading-relaxed">
                {coaching.primaryLever.prescription}
              </p>
            </div>
          )}
          {coaching.secondaryLever && (
            <div className="rounded border border-border p-2">
              <div className="text-xs font-medium text-text-secondary mb-0.5">
                Also: {coaching.secondaryLever.displayName}
              </div>
              <p className="font-sans text-xs text-text-muted">
                {coaching.secondaryLever.prescription}
              </p>
            </div>
          )}
        </section>
      )}

      {/* Lengths table */}
      {lengths.length > 0 && (
        <section className="mb-5">
          <h2 className="text-xs font-semibold uppercase tracking-widest text-text-secondary mb-2">
            All Lengths
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="border-b border-border text-text-muted text-2xs uppercase tracking-wide">
                  <th className="text-left py-1 pr-3 font-medium">#</th>
                  <th className="text-left py-1 pr-3 font-medium">Type</th>
                  <th className="text-left py-1 pr-3 font-medium">Stroke</th>
                  <th className="text-left py-1 pr-3 font-medium">Dist</th>
                  <th className="text-left py-1 pr-3 font-medium">Time</th>
                  <th className="text-left py-1 pr-3 font-medium">Pace</th>
                  <th className="text-left py-1 pr-3 font-medium">SWOLF</th>
                  <th className="text-left py-1 pr-3 font-medium">Strokes</th>
                  <th className="text-left py-1 font-medium">HR</th>
                </tr>
              </thead>
              <tbody>
                {lengths.map((l) => (
                  <tr
                    key={l.lengthId}
                    className={`border-b border-border/40 last:border-0 ${
                      !l.isActive ? "text-text-muted" : ""
                    }`}
                  >
                    <td className="py-0.5 pr-3 tabular-nums">{l.lengthNumber}</td>
                    <td className="py-0.5 pr-3">{l.isActive ? "swim" : "rest"}</td>
                    <td className="py-0.5 pr-3 capitalize">{l.strokeType ?? "—"}</td>
                    <td className="py-0.5 pr-3 tabular-nums">
                      {l.distanceM != null ? `${l.distanceM.toFixed(0)}m` : "—"}
                    </td>
                    <td className="py-0.5 pr-3 tabular-nums">
                      {l.timeSeconds != null ? `${l.timeSeconds.toFixed(1)}s` : "—"}
                    </td>
                    <td className="py-0.5 pr-3 tabular-nums">
                      {l.paceSecondsPer100M != null ? fmtPace(l.paceSecondsPer100M) : "—"}
                    </td>
                    <td className="py-0.5 pr-3 tabular-nums">
                      {l.swolf != null ? l.swolf.toFixed(1) : "—"}
                    </td>
                    <td className="py-0.5 pr-3 tabular-nums">
                      {l.strokeCount ?? "—"}
                    </td>
                    <td className="py-0.5 tabular-nums">
                      {l.hrAvgBpm != null ? `${l.hrAvgBpm.toFixed(0)} bpm` : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Footer */}
      <footer className="border-t border-border pt-3 text-2xs text-text-muted flex justify-between">
        <span>GarminLens · {activity.activityId}</span>
        <span>Generated {new Date(generatedAt).toLocaleString()}</span>
      </footer>
    </div>
  );
}
