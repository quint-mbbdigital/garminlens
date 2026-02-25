import { api } from "@/lib/api";
import { ActivityDetail } from "@/components/drawer/ActivityDetail";
import { notFound } from "next/navigation";

export const dynamic = "force-dynamic";

interface Props { params: Promise<{ id: string }> }

export default async function ActivityPage({ params }: Props) {
  const { id } = await params;
  try {
    // Fetch config tokens and defaults first (not activity-type-dependent).
    const [uiTokens, defaults] = await Promise.all([
      api.getUITokens(),
      api.getDefaults(),
    ]);
    const activityType = defaults.defaultActivityType;

    const [activity, lengths, sets, metrics, coaching, workout, allActivities] = await Promise.all([
      api.getActivity(id),
      api.getLengths(id),
      api.getSets(id),
      api.getMetrics(id),
      api.getCoaching(id).catch(() => null),
      api.getWorkout(id).catch(() => null),
      api.listActivities(activityType, 20),
    ]);
    return (
      <ActivityDetail
        activity={activity}
        lengths={lengths}
        sets={sets}
        metrics={metrics}
        coaching={coaching}
        allActivities={allActivities}
        uiTokens={uiTokens}
        dashboardMetrics={uiTokens.dashboardMetrics}
        scoreThresholds={defaults.scoreDisplayThresholds}
        workout={workout}
      />
    );
  } catch {
    notFound();
  }
}
