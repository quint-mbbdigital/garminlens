/**
 * Typed API client for the GarminLens FastAPI backend.
 *
 * Server Components (Node.js): fetch() requires absolute URLs. Call the FastAPI
 * backend directly at GARMINLENS_API_URL (default: http://127.0.0.1:8000).
 *
 * Client Components (browser): use the relative /api path, which Next.js rewrites
 * to the backend per next.config.ts.
 */

import type {
  Activity, ClusterResponse, CoachingCritique, CompareResponse, Defaults,
  ExperimentSummary, ExperimentWeekRow,
  Length, MetricCatalogEntry, MetricValue, Notification, PRRecord,
  QualityDashboardResponse, SessionReport, Set, Streak, TrendSeries, UITokens, WorkoutPlan,
} from "@/lib/types";

async function get<T>(path: string, params?: Record<string, string>): Promise<T> {
  const isServer = typeof window === "undefined";
  const [origin, prefix] = isServer
    ? [process.env.GARMINLENS_API_URL ?? "http://127.0.0.1:8000", ""]
    : ["http://localhost:3000", "/api"];

  const url = new URL(prefix + path, origin);
  if (params) Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));
  const res = await fetch(url.toString(), { next: { revalidate: 30 } });
  if (!res.ok) throw new Error(`API ${path} → ${res.status}`);
  return res.json() as Promise<T>;
}

export const api = {
  // Activities
  listActivities: (activityType = "swim", limit = 100) =>
    get<Activity[]>(`/activities`, { activity_type: activityType, limit: String(limit) }),
  getActivity: (id: string) =>
    get<Activity>(`/activities/${id}`),
  getLengths: (id: string, activeOnly = false) =>
    get<Length[]>(`/activities/${id}/lengths`, activeOnly ? { activeOnly: "true" } : {}),
  getSets: (id: string) =>
    get<Set[]>(`/activities/${id}/sets`),
  getMetrics: (id: string) =>
    get<MetricValue[]>(`/activities/${id}/metrics`),

  // Analytics
  getTrends: (activityType = "swim") =>
    get<TrendSeries[]>(`/analytics/trends`, { activity_type: activityType }),
  getPRs: (activityType = "swim") =>
    get<Record<string, PRRecord>>(`/analytics/prs`, { activity_type: activityType }),
  getStreak: (activityType = "swim") =>
    get<Streak>(`/analytics/streak`, { activity_type: activityType }),

  // Coaching
  getCoaching: (id: string) =>
    get<CoachingCritique>(`/coaching/${id}`),
  getWorkout: (id: string) =>
    get<WorkoutPlan>(`/coaching/${id}/workout`),
  getSessionReport: (id: string) =>
    get<SessionReport>(`/activities/${id}/report`),
  getNotifications: (activityType = "swim") =>
    get<Notification[]>(`/coaching/notifications/all`, { activity_type: activityType }),

  // Experiments
  getExperiments: () =>
    get<ExperimentSummary[]>(`/experiments`),
  getExperimentWeeks: (id: string, activityType = "swim") =>
    get<ExperimentWeekRow[]>(`/experiments/${id}/weeks`, { activity_type: activityType }),

  // Config
  getUITokens: () =>
    get<UITokens>(`/config/ui-tokens`),
  getDefaults: () =>
    get<Defaults>(`/config/defaults`),
  getMetricCatalog: (activityType?: string) =>
    get<MetricCatalogEntry[]>(`/config/metrics`, activityType ? { activity_type: activityType } : {}),

  // Compare + Quality
  compareActivities: (idA: string, idB: string) =>
    get<CompareResponse>(`/analytics/compare`, { activity_a: idA, activity_b: idB }),
  getQualityDashboard: (activityType?: string) =>
    get<QualityDashboardResponse>(`/analytics/quality`, activityType ? { activity_type: activityType } : {}),
  getClusters: (activityType = "swim") =>
    get<ClusterResponse>(`/analytics/clusters`, { activity_type: activityType }),
};
