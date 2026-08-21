"use client";

import { useCallback } from "react";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { listLiveCalls } from "@/lib/api/services/campaigns";

export default function LiveMonitoringPage() {
  const fetchLive = useCallback((token: string) => listLiveCalls(token), []);
  const { data, loading, error, refresh } = useAsyncQuery(fetchLive);

  return (
    <div>
      <PageHeader
        title="Live Monitoring"
        description="Authorized view of in-progress AI voice conversations."
      />
      {loading && <LoadingState message="Loading live calls..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {!loading && !error && (data?.length ?? 0) === 0 && (
        <p className="text-sm text-muted-foreground">No active calls right now.</p>
      )}
      <div className="grid gap-4">
        {(Array.isArray(data) ? data : []).map((call) => (
          <Card key={call.id}>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-lg">{call.campaignName || "Unassigned campaign"}</CardTitle>
              <Badge>{call.status}</Badge>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              <p>
                Agent {call.agentName || call.agentId} · {call.direction} · {call.phoneNumber || "hidden"}
              </p>
              <p>Duration {call.durationSeconds ?? 0}s · Action {call.currentAction || "speaking"}</p>
              {call.transcript && <p className="line-clamp-3">{call.transcript}</p>}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
