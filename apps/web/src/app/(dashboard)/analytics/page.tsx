"use client";

import { useCallback } from "react";
import { PageHeader } from "@/components/shared/page-header";
import {
  BackendPendingBanner,
  ErrorState,
  LoadingState,
} from "@/components/shared/status-states";
import { MetricCard, AnalyticsOverviewSkeleton } from "@/components/features/analytics/metric-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useAsyncQuery } from "@/hooks/use-async-query";
import {
  getAgentAnalytics,
  getAnalyticsOverview,
  getCallAnalytics,
  getIntelligenceAnalytics,
} from "@/lib/api/services/analytics";
import { formatDuration } from "@cognicall/shared";

interface AnalyticsData {
  overview: Awaited<ReturnType<typeof getAnalyticsOverview>>;
  callAnalytics: Awaited<ReturnType<typeof getCallAnalytics>>;
  intelligence: Awaited<ReturnType<typeof getIntelligenceAnalytics>>;
  agents: Awaited<ReturnType<typeof getAgentAnalytics>>;
}

function SimpleBarChart({
  dataPoints,
}: {
  dataPoints: Record<string, unknown>[];
}) {
  if (dataPoints.length === 0) {
    return (
      <p className="py-12 text-center text-sm text-muted-foreground">
        No chart data available yet.
      </p>
    );
  }

  const values = dataPoints.map((point) => {
    const label = String(point.label ?? point.date ?? point.period ?? "");
    const value = Number(point.value ?? point.count ?? point.total ?? 0);
    return { label, value };
  });

  const maxValue = Math.max(...values.map((v) => v.value), 1);

  return (
    <div className="flex h-64 items-end gap-2 pt-4">
      {values.map((item, index) => (
        <div key={index} className="flex flex-1 flex-col items-center gap-2">
          <div className="relative flex w-full flex-1 items-end">
            <div
              className="w-full rounded-t bg-primary transition-all"
              style={{ height: `${(item.value / maxValue) * 100}%`, minHeight: item.value > 0 ? "4px" : "0" }}
              title={`${item.label}: ${item.value}`}
            />
          </div>
          <span className="max-w-full truncate text-[10px] text-muted-foreground">
            {item.label || `#${index + 1}`}
          </span>
        </div>
      ))}
    </div>
  );
}

function DistributionList({
  items,
  labelKey,
}: {
  items: { [key: string]: string | number }[];
  labelKey: string;
}) {
  if (items.length === 0) {
    return <p className="text-sm text-muted-foreground">No data yet.</p>;
  }
  return (
    <ul className="space-y-2">
      {items.map((item) => (
        <li key={String(item[labelKey])} className="flex items-center justify-between text-sm">
          <span className="capitalize">{String(item[labelKey]).replace(/_/g, " ")}</span>
          <Badge variant="secondary">{String(item.count)}</Badge>
        </li>
      ))}
    </ul>
  );
}

export default function AnalyticsPage() {
  const fetchAnalytics = useCallback(async (token: string): Promise<AnalyticsData> => {
    const [overview, callAnalytics, intelligence, agents] = await Promise.all([
      getAnalyticsOverview(token),
      getCallAnalytics(token),
      getIntelligenceAnalytics(token),
      getAgentAnalytics(token),
    ]);
    return { overview, callAnalytics, intelligence, agents };
  }, []);

  const { data, loading, error, backendPending, refresh } =
    useAsyncQuery<AnalyticsData>(fetchAnalytics);

  return (
    <div>
      <PageHeader
        title="Analytics"
        description="Call metrics, agent performance, and operational insights."
      />

      {backendPending && (
        <div className="mb-6">
          <BackendPendingBanner feature="Analytics API" message={error ?? undefined} />
        </div>
      )}

      {loading && !backendPending && <AnalyticsOverviewSkeleton />}

      {error && !backendPending && !loading && (
        <ErrorState message={error} onRetry={() => void refresh()} />
      )}

      {!loading && !error && !backendPending && data && (
        <>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            <MetricCard title="Total Calls" value={data.overview.totalCalls} />
            <MetricCard title="Completed Calls" value={data.overview.completedCalls} />
            <MetricCard
              title="Avg Duration"
              value={formatDuration(data.overview.avgCallDurationSeconds)}
            />
            <MetricCard
              title="Success Rate"
              value={`${Math.round(data.overview.successRate)}%`}
            />
          </div>

          <div className="mt-4 grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            <MetricCard
              title="Resolution Rate"
              value={
                data.overview.resolutionRate != null
                  ? `${Math.round(data.overview.resolutionRate)}%`
                  : "—"
              }
            />
            <MetricCard
              title="Escalation Rate"
              value={
                data.overview.escalationRate != null
                  ? `${Math.round(data.overview.escalationRate)}%`
                  : "—"
              }
            />
            <MetricCard
              title="Avg Quality"
              value={
                data.overview.avgQualityScore != null
                  ? Math.round(data.overview.avgQualityScore)
                  : "—"
              }
            />
            <MetricCard
              title="Intelligence Processed"
              value={data.overview.intelligenceProcessedCount}
            />
          </div>

          <div className="mt-8 grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Call Volume</CardTitle>
              </CardHeader>
              <CardContent>
                <SimpleBarChart dataPoints={data.callAnalytics.dataPoints} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Period Summary</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                {data.callAnalytics.period && (
                  <p className="text-sm text-muted-foreground">
                    Period: {data.callAnalytics.period}
                  </p>
                )}
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <p className="text-2xl font-bold">{data.callAnalytics.totalCalls}</p>
                    <p className="text-xs text-muted-foreground">Total calls</p>
                  </div>
                  <div>
                    <p className="text-2xl font-bold">{data.callAnalytics.inboundCalls}</p>
                    <p className="text-xs text-muted-foreground">Inbound</p>
                  </div>
                  <div>
                    <p className="text-2xl font-bold">{data.callAnalytics.outboundCalls}</p>
                    <p className="text-xs text-muted-foreground">Outbound</p>
                  </div>
                  <div>
                    <p className="text-2xl font-bold">
                      {formatDuration(data.callAnalytics.avgDurationSeconds)}
                    </p>
                    <p className="text-xs text-muted-foreground">Avg duration</p>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="mt-8 grid gap-6 lg:grid-cols-3">
            <Card>
              <CardHeader>
                <CardTitle>Sentiment Distribution</CardTitle>
              </CardHeader>
              <CardContent>
                {Object.keys(data.intelligence.sentimentDistribution).length ? (
                  <ul className="space-y-2 text-sm">
                    {Object.entries(data.intelligence.sentimentDistribution).map(([key, count]) => (
                      <li key={key} className="flex justify-between">
                        <span className="capitalize">{key}</span>
                        <Badge variant="secondary">{count}</Badge>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-muted-foreground">No sentiment data yet.</p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Top Intents</CardTitle>
              </CardHeader>
              <CardContent>
                <DistributionList items={data.intelligence.topIntents} labelKey="intent" />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Top Topics</CardTitle>
              </CardHeader>
              <CardContent>
                <DistributionList items={data.intelligence.topTopics} labelKey="topic" />
              </CardContent>
            </Card>
          </div>

          {data.agents.length > 0 && (
            <Card className="mt-8">
              <CardHeader>
                <CardTitle>Agent Performance</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b text-left text-muted-foreground">
                        <th className="pb-2 pr-4">Agent</th>
                        <th className="pb-2 pr-4">Calls</th>
                        <th className="pb-2 pr-4">Success</th>
                        <th className="pb-2 pr-4">Resolution</th>
                        <th className="pb-2 pr-4">Avg Duration</th>
                        <th className="pb-2 pr-4">Quality</th>
                        <th className="pb-2">Top Intent</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.agents.map((agent) => (
                        <tr key={agent.agentId} className="border-b last:border-0">
                          <td className="py-3 pr-4 font-medium">{agent.agentName}</td>
                          <td className="py-3 pr-4">{agent.totalCalls}</td>
                          <td className="py-3 pr-4">{Math.round(agent.successRate)}%</td>
                          <td className="py-3 pr-4">
                            {agent.resolutionRate != null
                              ? `${Math.round(agent.resolutionRate)}%`
                              : "—"}
                          </td>
                          <td className="py-3 pr-4">
                            {formatDuration(agent.avgDurationSeconds)}
                          </td>
                          <td className="py-3 pr-4">
                            {agent.avgQualityScore != null
                              ? Math.round(agent.avgQualityScore)
                              : "—"}
                          </td>
                          <td className="py-3 capitalize">
                            {agent.topIntent?.replace(/_/g, " ") ?? "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          )}
        </>
      )}

      {backendPending && !loading && (
        <LoadingState message="Analytics will populate once the backend is ready." />
      )}
    </div>
  );
}
