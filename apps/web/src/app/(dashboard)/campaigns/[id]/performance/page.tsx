"use client";

import { useCallback } from "react";
import { useParams } from "next/navigation";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { getCampaignIntelligence } from "@/lib/api/services/autonomy";

export default function CampaignPerformancePage() {
  const params = useParams();
  const id = params.id as string;
  const fetchPerf = useCallback((token: string) => getCampaignIntelligence(token, id), [id]);
  const { data, loading, error, refresh } = useAsyncQuery(fetchPerf);

  const stats = (data?.statistics as Record<string, unknown> | undefined) || {};
  const variants = (data?.variant_performance as Record<string, Record<string, number>> | undefined) || {};
  const quality = (data?.quality as Record<string, unknown> | undefined) || {};
  const cost = (data?.cost as Record<string, unknown> | undefined) || {};
  const windows = (data?.calling_windows as Record<string, Record<string, number>> | undefined) || {};
  const problems = (data?.problems as Array<Record<string, unknown>> | undefined) || [];

  return (
    <div>
      <PageHeader
        title="Campaign performance"
        description="Tenant-scoped campaign quality, windows, cost, and optimization evidence."
      />
      {loading && <LoadingState message="Loading campaign performance..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {data && (
        <div className="grid gap-4">
          <Card>
            <CardHeader>
              <CardTitle>Call outcomes</CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 text-sm text-muted-foreground">
              <p>Total {String(stats.total_calls ?? 0)}</p>
              <p>Completed {String(stats.completed_calls ?? 0)}</p>
              <p>Failed {String(stats.failed_calls ?? 0)}</p>
              <p>No-answer {String(stats.no_answer_calls ?? 0)}</p>
              <p>Concurrency cap {String(data.max_concurrent_calls ?? 1)}</p>
              <p>Quality {String(quality.average_quality ?? "unavailable")}</p>
              <p>Resolution {String(quality.resolution_rate ?? "unavailable")}</p>
              <p>Sentiment {String(quality.sentiment ?? "unavailable")}</p>
              <p>
                Cost ({String(cost.pricing_mode ?? "unavailable")}): {String(cost.total_cost ?? "unavailable")}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Calling windows</CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 text-sm text-muted-foreground">
              {Object.keys(windows).length === 0 && <p>No hourly samples yet.</p>}
              {Object.entries(windows).map(([hour, bucket]) => (
                <p key={hour}>
                  Hour {hour}: {bucket.completed}/{bucket.total} completed
                </p>
              ))}
              {data.best_calling_window ? (
                <p>Best hour {String((data.best_calling_window as Record<string, unknown>).hour)}</p>
              ) : null}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Experiment variants</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              {Object.keys(variants).length === 0 && <p>No experiment assignments yet.</p>}
              {Object.entries(variants).map(([name, bucket]) => (
                <p key={name}>
                  {name}: {bucket.completed}/{bucket.total} completed, {bucket.failed} failed
                </p>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Detected problems</CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 text-sm text-muted-foreground">
              {problems.length === 0 && <p>No recurring problems above threshold.</p>}
              {problems.map((item) => (
                <p key={String(item.problem_type)}>
                  {String(item.problem_type)} ({String(item.observed)})
                </p>
              ))}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
