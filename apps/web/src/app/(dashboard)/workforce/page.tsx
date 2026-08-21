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
import { ROUTES } from "@/lib/constants";

export default function WorkforcePage() {
  const fetchData = useCallback(async (token: string) => {
    const [analytics, campaigns] = await Promise.all([
      getWorkforceAnalytics(token),
      listCampaigns(token),
    ]);
    return { analytics, campaigns };
  }, []);
  const { data, loading, error, refresh } = useAsyncQuery(fetchData);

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
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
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
