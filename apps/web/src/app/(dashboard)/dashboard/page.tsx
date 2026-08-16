"use client";

import { useCallback } from "react";
import Link from "next/link";
import { Phone, Bot, TrendingUp } from "lucide-react";
import { PageHeader } from "@/components/shared/page-header";
import {
  BackendPendingBanner,
  ErrorState,
  LoadingState,
} from "@/components/shared/status-states";
import { MetricCard, AnalyticsOverviewSkeleton } from "@/components/features/analytics/metric-card";
import { CallList } from "@/components/features/calls/call-list";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { getAnalyticsOverview } from "@/lib/api/services/analytics";
import { listCalls } from "@/lib/api/services/calls";
import { ROUTES } from "@/lib/constants";
import { formatDuration } from "@cognicall/shared";

interface DashboardData {
  overview: Awaited<ReturnType<typeof getAnalyticsOverview>>;
  recentCalls: Awaited<ReturnType<typeof listCalls>>;
}

export default function DashboardPage() {
  const fetchDashboard = useCallback(
    async (token: string): Promise<DashboardData> => {
      const [overview, recentCalls] = await Promise.all([
        getAnalyticsOverview(token),
        listCalls(token, { page: 1, pageSize: 5 }),
      ]);
      return { overview, recentCalls };
    },
    []
  );

  const { data, loading, error, backendPending, refresh } =
    useAsyncQuery<DashboardData>(fetchDashboard);

  return (
    <div>
      <PageHeader
        title="Dashboard"
        description="Overview of your AI voice workforce activity."
      />

      {backendPending && (
        <div className="mb-6">
          <BackendPendingBanner feature="Dashboard analytics" message={error ?? undefined} />
        </div>
      )}

      {loading && !backendPending && <AnalyticsOverviewSkeleton />}

      {!loading && error && !backendPending && (
        <ErrorState message={error} onRetry={() => void refresh()} />
      )}

      {!loading && !error && !backendPending && data && (
        <>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            <MetricCard
              title="Total Calls"
              value={data.overview.totalCalls}
              description="All time"
            />
            <MetricCard
              title="Active Agents"
              value={data.overview.activeAgents}
              description="Currently deployed"
            />
            <MetricCard
              title="Avg Duration"
              value={formatDuration(data.overview.avgCallDurationSeconds)}
              description="Per call"
            />
            <MetricCard
              title="Success Rate"
              value={`${Math.round(data.overview.successRate * 100)}%`}
              description="Completed successfully"
            />
          </div>

          <Card className="mt-8">
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>Recent Calls</CardTitle>
              <Button variant="outline" size="sm" asChild>
                <Link href={ROUTES.CALLS}>View all</Link>
              </Button>
            </CardHeader>
            <CardContent>
              {data.recentCalls.items.length === 0 ? (
                <p className="py-8 text-center text-sm text-muted-foreground">
                  No recent calls. Deploy an agent to get started.
                </p>
              ) : (
                <CallList calls={data.recentCalls.items} />
              )}
            </CardContent>
          </Card>

          <div className="mt-8 grid gap-4 md:grid-cols-3">
            <Card>
              <CardContent className="flex items-center gap-4 p-6">
                <Bot className="h-8 w-8 text-primary" />
                <div>
                  <p className="font-medium">Manage Agents</p>
                  <Button variant="link" className="h-auto p-0" asChild>
                    <Link href={ROUTES.AGENTS}>Go to agents</Link>
                  </Button>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="flex items-center gap-4 p-6">
                <Phone className="h-8 w-8 text-primary" />
                <div>
                  <p className="font-medium">Monitor Calls</p>
                  <Button variant="link" className="h-auto p-0" asChild>
                    <Link href={ROUTES.CALLS}>View calls</Link>
                  </Button>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="flex items-center gap-4 p-6">
                <TrendingUp className="h-8 w-8 text-primary" />
                <div>
                  <p className="font-medium">View Analytics</p>
                  <Button variant="link" className="h-auto p-0" asChild>
                    <Link href={ROUTES.ANALYTICS}>Open analytics</Link>
                  </Button>
                </div>
              </CardContent>
            </Card>
          </div>
        </>
      )}

      {backendPending && !loading && (
        <div className="mt-8">
          <LoadingState message="Dashboard metrics will appear once the backend is ready." />
        </div>
      )}
    </div>
  );
}
