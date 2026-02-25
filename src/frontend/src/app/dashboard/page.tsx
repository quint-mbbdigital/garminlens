import { api } from "@/lib/api";
import type { ClusterResponse, ExperimentSummary, QualityDashboardResponse } from "@/lib/types";
import { ThreeLensDashboard } from "@/components/dashboard/ThreeLensDashboard";

export const dynamic = "force-dynamic";

export default async function DashboardPage() {
  // Fetch defaults first so the activity type is not hardcoded.
  const [defaults, uiTokens, metricCatalog] = await Promise.all([
    api.getDefaults(),
    api.getUITokens(),
    api.getMetricCatalog(undefined),
  ]);
  const activityType = defaults.defaultActivityType;

  const [activities, trends, prs, streak, notifications, quality, clusters] = await Promise.all([
    api.listActivities(activityType, 20),
    api.getTrends(activityType),
    api.getPRs(activityType),
    api.getStreak(activityType),
    api.getNotifications(activityType),
    api.getQualityDashboard(activityType),
    api.getClusters(activityType).catch(() => null),
  ]);

  // Load coaching for the most recent activity
  const latestId = activities[0]?.activityId;
  const coaching = latestId ? await api.getCoaching(latestId) : null;

  // Load experiments + weeks for first template
  const experiments = await api.getExperiments();
  const experimentWeeks = experiments[0]
    ? await api.getExperimentWeeks(experiments[0].id, activityType)
    : [];

  return (
    <ThreeLensDashboard
      activities={activities}
      trends={trends}
      prs={prs}
      streak={streak}
      coaching={coaching}
      experimentWeeks={experimentWeeks}
      notifications={notifications}
      latestActivityId={latestId}
      dashboardMetrics={uiTokens.dashboardMetrics}
      defaultTimeWindowDays={(defaults.defaultTimeWindowDays as 7 | 14 | 28) ?? 28}
      uiTokens={uiTokens}
      scoreThresholds={defaults.scoreDisplayThresholds}
      quality={quality as QualityDashboardResponse}
      metricCatalog={metricCatalog}
      clusters={clusters as ClusterResponse | null}
      experiments={experiments as ExperimentSummary[]}
      activityType={activityType}
    />
  );
}
