"use client";

import { useCallback } from "react";
import { useParams } from "next/navigation";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { getAgentScore } from "@/lib/api/services/reliability";

export default function AgentPerformancePage() {
  const params = useParams();
  const id = params.id as string;
  const fetchScore = useCallback((token: string) => getAgentScore(token, id), [id]);
  const { data, loading, error, refresh } = useAsyncQuery(fetchScore);

  return (
    <div>
      <PageHeader
        title="Agent performance"
        description="Operational score from stored call outcomes. This is not customer satisfaction."
      />
      {loading && <LoadingState message="Scoring agent..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {data && (
        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Score {data.score}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              <p>{data.label}</p>
              <p>CSAT claimed: {data.csatClaimed ? "yes" : "no"}</p>
              <p>Total calls {String(data.metrics.total_calls ?? 0)}</p>
              <p>Completed {String(data.metrics.completed_calls ?? 0)}</p>
              <p>Failed {String(data.metrics.failed_calls ?? 0)}</p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Components</CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 text-sm text-muted-foreground">
              {Object.entries(data.components).map(([key, value]) => (
                <p key={key}>
                  {key}: {value} (weight {data.weights[key] ?? 0})
                </p>
              ))}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
