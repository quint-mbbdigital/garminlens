// TypeScript interfaces mirroring Phase 6 API response schemas (camelCase).

export interface Activity {
  activityId: string;
  activityType: string;
  startTs: string;
  endTs?: string;
  durationSeconds?: number;
  distanceM?: number;
  deviceId?: string;
  rawFitHash: string;
  ingestedAt: string;
  schemaVersion: number;
  metadata: Record<string, unknown>;
}

export interface Length {
  lengthId: string;
  activityId: string;
  lengthNumber: number;
  isActive: boolean;
  strokeType?: string;
  distanceM?: number;
  timeSeconds?: number;
  strokeCount?: number;
  paceSecondsPer100M?: number;
  swolf?: number;
  dpsM?: number;
  hrAvgBpm?: number;
  cadence?: number;
  provenance?: Record<string, unknown>;
}

export interface Set {
  setId: string;
  activityId: string;
  setNumber: number;
  label: string;
  lengthCount: number;
  totalDistanceM: number;
  totalTimeSeconds: number;
  restSeconds: number;
  avgPace?: number;
  avgSwolf?: number;
  strokeMix: Record<string, number>;
}

export interface MetricValue {
  metricId: string;
  displayName: string;
  value?: number;
  valueJson?: Record<string, unknown>;
  unit: string;
  category: string;
  computedAt: string;
}

export interface TrendPoint {
  date: string;
  value: number;
  activityId: string;
  ciLower?: number | null;
  ciUpper?: number | null;
}

export interface TrendSeries {
  metricId: string;
  displayName: string;
  unit: string;
  points: TrendPoint[];
  rolling7D: (number | null)[];
  rolling14D: (number | null)[];
  rolling28D: (number | null)[];
  latestValue?: number | null;
  delta28D?: number | null;
}

export interface PRRecord {
  metricId: string;
  displayName: string;
  value: number;
  activityId: string;
  date: string;
  unit: string;
  isCurrent: boolean;
  strokeType?: string;  // Non-null for per-stroke PRs (e.g. "freestyle")
}

export interface Streak {
  currentStreakDays: number;
  currentStreakSessions: number;
  longestStreakDays: number;
  lastSessionDate?: string;
  sessionsThisWeek: number;
  sessionsLast4Weeks: number;
}

export interface LeverResult {
  leverId: string;
  displayName: string;
  triggered: boolean;
  triggerValue?: number;
  threshold?: number;
  score: number;
  prescription: string;
  evidenceMetric: string;
}

export interface CoachingCritique {
  activityId: string;
  summary: string;
  primaryLever?: LeverResult;
  secondaryLever?: LeverResult;
  allLevers: LeverResult[];
}

export interface ExperimentSummary {
  id: string;
  displayName: string;
  description: string;
  activityType: string;
}

export interface ExperimentWeekRow {
  weekNumber: number;
  weekStart: string;
  weekEnd: string;
  sessions: number;
  metrics: Record<string, number | null>;
  score?: number;
  targetsMet: string[];
  isCurrentWeek: boolean;
}

/** One KPI sparkline card on the trend-lens dashboard. Sourced from config/ui/tokens.yaml. */
export interface DashboardMetric {
  id: string;
  label: string;
  color: string;
  higherIsBetter: boolean;
  formatType: "score" | "pace" | "distance" | "score_100";
}

export interface UITokens {
  strokeTokens: Record<string, { color: string; colorMuted: string; icon: string; short: string; displayName: string }>;
  setTokens: Record<string, { color: string; displayName: string; short: string }>;
  restToken: { color: string; displayName: string; short: string };
  themes: Record<string, unknown>;
  activeTheme: string;
  /** Dashboard KPI cards — replaces the hardcoded KEY_METRICS array in TrendLens. */
  dashboardMetrics: DashboardMetric[];
  /** Per-activity-type icon + color tokens from config/ui/tokens.yaml. */
  activityTypeTokens: Record<string, { icon: string; color: string }>;
}

export interface Notification {
  notificationType: string;
  message: string;
  activityId?: string;
  severity: "info" | "success" | "warning";
}

export interface ScoreDisplayThresholds {
  good: number;
  ok: number;
}

export interface Defaults {
  defaultTheme: string;
  defaultUnitSystem: string;
  defaultTimeWindowDays: number;
  defaultActivityType: string;
  scoreDisplayThresholds: ScoreDisplayThresholds;
}

export interface MetricCatalogEntry {
  metricId: string;
  displayName: string;
  unit: string;
  category: string;
  trendable: boolean;
  higherIsBetter: boolean | null;
  formatType: string | null;
}

export interface MetricDiffEntry {
  metricId: string;
  displayName: string;
  unit: string;
  valueA: number | null;
  valueB: number | null;
  delta: number | null;
  improved: boolean | null;
}

export interface CompareResponse {
  activityIdA: string;
  activityIdB: string;
  headerA: string;
  headerB: string;
  diffs: MetricDiffEntry[];
}

export interface QualityFlagSummary {
  flag: string;
  count: number;
  activityIds: string[];
  severity?: "high" | "medium" | "low";
}

export interface QualityDashboardResponse {
  totalActivities: number;
  activitiesWithFlags: number;
  flagSummaries: QualityFlagSummary[];
}

export interface ClusterResponse {
  clusterMap: Record<string, number>;
  clusterLabels: string[];
  clusterColors: string[];
}

export interface SessionReport {
  activity: Activity;
  metrics: MetricValue[];
  lengths: Length[];
  coaching: CoachingCritique | null;
  generatedAt: string;
}

export interface WorkoutSet {
  reps: number;
  distanceM: number;
  restSeconds: number;
  intensity: "easy" | "moderate" | "hard";
  stroke: string | null;
  targetHint: string | null;
}

export interface WorkoutPlan {
  activityId: string;
  focus: string;
  sets: WorkoutSet[];
  rationale: string;
  primaryStroke: string | null;
  totalDistanceM: number;
  estimatedDurationMinutes: number;
  markdown: string;
}
