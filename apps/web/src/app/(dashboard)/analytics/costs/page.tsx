"use client";

import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { getCostSummary } from "@/lib/api/services/autonomy";

export default function CostAnalyticsPage() {
  const { data, loading, error, refresh } = useAsyncQuery(getCostSummary);
  const mode = String(data?.pricing_mode ?? "unavailable");

  return (
    <div>
      <PageHeader
        title="Cost analytics"
        description="Provider usage costs. Values are labeled actual, estimated, or unavailable — never presented as invoices unless rates are configured."
      />
      {loading && <LoadingState message="Loading cost analytics..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {data && (
        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>Summary</CardTitle>
              <Badge variant={mode === "unavailable" ? "outline" : "secondary"}>{mode}</Badge>
            </CardHeader>
            <CardContent className="space-y-1 text-sm text-muted-foreground">
              <p>Total {String(data.total_cost ?? "unavailable")}</p>
              <p>Cost per call {String(data.cost_per_call ?? "unavailable")}</p>
              <p>Cost per resolution {String(data.cost_per_resolution ?? "unavailable")}</p>
              <p>Calls {String(data.call_count ?? 0)}</p>
              <p>{String(data.note ?? "")}</p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>By agent</CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 text-sm text-muted-foreground">
              {((data.by_agent as Array<Record<string, unknown>>) || []).length === 0 && (
                <p>No agent cost samples.</p>
              )}
              {((data.by_agent as Array<Record<string, unknown>>) || []).map((row) => (
                <p key={String(row.id)}>
                  {String(row.id)}: {String(row.total)} ({String(row.count)} calls)
                </p>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>By campaign</CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 text-sm text-muted-foreground">
              {((data.by_campaign as Array<Record<string, unknown>>) || []).length === 0 && (
                <p>No campaign cost samples.</p>
              )}
              {((data.by_campaign as Array<Record<string, unknown>>) || []).map((row) => (
                <p key={String(row.id)}>
                  {String(row.id)}: {String(row.total)} ({String(row.count)} calls)
                </p>
              ))}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
