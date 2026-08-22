"use client";

import { useCallback } from "react";
import { useParams } from "next/navigation";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { getCampaignReliabilityPerformance } from "@/lib/api/services/reliability";

export default function CampaignPerformancePage() {
  const params = useParams();
  const id = params.id as string;
  const fetchPerf = useCallback(
    (token: string) => getCampaignReliabilityPerformance(token, id),
    [id]
  );
  const { data, loading, error, refresh } = useAsyncQuery(fetchPerf);

  const stats = (data?.statistics as Record<string, unknown> | undefined) || {};
  const variants = (data?.variant_performance as Record<string, Record<string, number>> | undefined) || {};

  return (
    <div>
      <PageHeader
        title="Campaign performance"
        description="Tenant-scoped campaign metrics and foundational experiment variants."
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
        </div>
      )}
    </div>
  );
}
