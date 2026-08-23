"use client";

import { useCallback } from "react";
import Link from "next/link";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { MetricCard } from "@/components/features/analytics/metric-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { getWorkforceAnalytics, listCampaigns } from "@/lib/api/services/campaigns";
import { getWorkforceDashboard, listWorkforces } from "@/lib/api/services/workforce";
import { ROUTES } from "@/lib/constants";

export default function WorkforcePage() {
  const fetchData = useCallback(async (token: string) => {
    const [analytics, campaigns, dashboard, workforces] = await Promise.all([
      getWorkforceAnalytics(token),
      listCampaigns(token),
      getWorkforceDashboard(token).catch(() => null),
      listWorkforces(token).catch(() => ({ items: [], total: 0 })),
    ]);
    return { analytics, campaigns, dashboard, workforces };
  }, []);
  const { data, loading, error, refresh } = useAsyncQuery(fetchData);
  const firstWorkforceId = data?.workforces?.items?.[0]?.id as string | undefined;

  return (
    <div>
      <PageHeader
        title="AI Workforce"
        description="Autonomous resolution performance across campaigns and agents."
      />
      {loading && <LoadingState message="Loading workforce metrics..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {!loading && data && (
        <>
          {data.dashboard && (
            <>
              <h2 className="mb-3 text-lg font-semibold">Workforce Health</h2>
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
                <MetricCard title="Healthy agents" value={data.dashboard.health.healthy} />
                <MetricCard title="Degraded agents" value={data.dashboard.health.degraded} />
                <MetricCard title="Unavailable agents" value={data.dashboard.health.unavailable} />
                <MetricCard
                  title="Utilization"
                  value={`${data.dashboard.workload.utilization}%`}
                  description={`${data.dashboard.workload.active_calls} active / ${data.dashboard.workload.queued_calls} queued`}
                />
              </div>
              <h2 className="mb-3 mt-6 text-lg font-semibold">Routing</h2>
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
                <MetricCard title="Routing volume" value={data.dashboard.routing.volume} />
                <MetricCard title="Routing success" value={data.dashboard.routing.success} />
                <MetricCard title="Handoffs" value={data.dashboard.routing.handoffs} />
                <MetricCard
                  title="Quality"
                  value={data.dashboard.performance.quality ?? "n/a"}
                  description="Observed quality, not estimated CSAT"
                />
              </div>
              <h2 className="mb-3 mt-6 text-lg font-semibold">Cost</h2>
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
                <MetricCard title="Cost per call" value={data.dashboard.cost.cost_per_call ?? "unavailable"} />
                <MetricCard
                  title="Cost per resolution"
                  value={data.dashboard.cost.cost_per_resolution ?? "unavailable"}
                />
              </div>
            </>
          )}
          <div className="mt-6 grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            <MetricCard
              title="Autonomous Resolution Rate"
              value={`${data.analytics.autonomousResolutionRate}%`}
              description="Verified autonomously_resolved / eligible completed calls"
            />
            <MetricCard
              title="Autonomously resolved"
              value={data.analytics.autonomouslyResolved}
              description={`${data.analytics.eligibleCompletedCalls} eligible completed calls`}
            />
            <MetricCard
              title="Unresolved"
              value={data.analytics.unresolved}
              description="Completed without a verified resolution"
            />
            <MetricCard
              title="Exceptional fallback"
              value={data.analytics.exceptionalFallback}
              description="Not counted as autonomous resolution"
            />
          </div>
          <div className="mt-6 flex gap-3">
            <Button asChild variant="outline">
              <Link href={ROUTES.WORKFORCE_NETWORK}>Agent network</Link>
            </Button>
            {firstWorkforceId && (
              <Button asChild variant="outline">
                <Link href={ROUTES.WORKFORCE_DETAIL(firstWorkforceId)}>Workflows & routing</Link>
              </Button>
            )}
          </div>
          <Card className="mt-6">
            <CardHeader>
              <CardTitle>Campaigns</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {(data.campaigns.items ?? []).length === 0 && (
                <p className="text-sm text-muted-foreground">No campaigns yet.</p>
              )}
              {(data.campaigns.items ?? []).map((campaign) => (
                <div key={campaign.id} className="flex items-center justify-between rounded-md border p-3">
                  <div>
                    <p className="font-medium">{campaign.name}</p>
                    <p className="text-sm text-muted-foreground">{campaign.status}</p>
                  </div>
                  <Button asChild variant="outline">
                    <Link href={ROUTES.CAMPAIGN_DETAIL(campaign.id)}>Open</Link>
                  </Button>
                </div>
              ))}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
