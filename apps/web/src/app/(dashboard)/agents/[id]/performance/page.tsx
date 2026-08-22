"use client";

import { useCallback } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { getAgentPerformanceDetail } from "@/lib/api/services/autonomy";
import { ROUTES } from "@/lib/constants";

export default function AgentPerformancePage() {
  const params = useParams();
  const id = params.id as string;
  const fetchScore = useCallback((token: string) => getAgentPerformanceDetail(token, id), [id]);
  const { data, loading, error, refresh } = useAsyncQuery(fetchScore);
  const quality = (data?.quality as Record<string, unknown> | undefined) || {};
  const cost = (data?.cost as Record<string, unknown> | undefined) || {};
  const components = (data?.components as Record<string, number> | undefined) || {};
  const weights = (data?.weights as Record<string, number> | undefined) || {};
  const versions = (data?.versions as Array<Record<string, unknown>> | undefined) || [];
  const history = (data?.optimization_history as Array<Record<string, unknown>> | undefined) || [];

  return (
    <div>
      <PageHeader
        title="Agent performance"
        description="Operational score from stored call outcomes. This is not customer satisfaction."
        action={
          <Button variant="outline" asChild>
            <Link href={ROUTES.AGENT_VERSIONS(id)}>Versions</Link>
          </Button>
        }
      />
      {loading && <LoadingState message="Scoring agent..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {data && (
        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Score {String(data.score ?? 0)}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              <p>{String(data.label ?? "operational_performance")}</p>
              <p>CSAT claimed: {data.csat_claimed ? "yes" : "no"}</p>
              <p>Quality {String(quality.average_quality ?? "unavailable")}</p>
              <p>Resolution {String(quality.resolution_rate ?? "unavailable")}</p>
              <p>Accuracy {String(quality.accuracy ?? "unavailable")}</p>
              <p>Sentiment {String(quality.sentiment ?? "unavailable")}</p>
              <p>
                Cost ({String(cost.pricing_mode ?? "unavailable")}): {String(cost.total_cost ?? "unavailable")}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Components</CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 text-sm text-muted-foreground">
              {Object.entries(components).map(([key, value]) => (
                <p key={key}>
                  {key}: {value} (weight {weights[key] ?? 0})
                </p>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Version comparison</CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 text-sm text-muted-foreground">
              {versions.length === 0 && <p>No published versions yet.</p>}
              {versions.map((row) => {
                const metrics = (row.metrics as Record<string, unknown>) || {};
                return (
                  <p key={String(row.id)}>
                    v{String(row.version_number)} {String(row.status)} · sample {String(metrics.sample ?? 0)} ·
                    quality {String(metrics.average_quality ?? "unavailable")}
                  </p>
                );
              })}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Optimization history</CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 text-sm text-muted-foreground">
              {history.length === 0 && <p>No optimization actions recorded.</p>}
              {history.map((row) => (
                <p key={String(row.id)}>
                  {String(row.category)} · {String(row.status)} · {String(row.safety_class ?? "unclassified")}
                </p>
              ))}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
