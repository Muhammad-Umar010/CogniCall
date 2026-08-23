"use client";

import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { listLiveCalls, type LiveMonitoredCall } from "@/lib/api/services/campaigns";
import { useAuthStore } from "@/store/auth-store";

export default function LiveMonitoringPage() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const [data, setData] = useState<LiveMonitoredCall[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    async (silent = false) => {
      if (!accessToken) {
        setLoading(false);
        setError("You must be signed in to load this data.");
        return;
      }
      if (!silent) setLoading(true);
      try {
        const next = await listLiveCalls(accessToken);
        setData(next);
        setError(null);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load live calls");
      } finally {
        setLoading(false);
      }
    },
    [accessToken]
  );

  useEffect(() => {
    void load(false);
    const timer = window.setInterval(() => {
      void load(true);
    }, 3000);
    return () => window.clearInterval(timer);
  }, [load]);

  return (
    <div>
      <PageHeader
        title="Live Monitoring"
        description="Authorized observational view of in-progress AI voice conversations."
      />
      {loading && <LoadingState message="Loading live calls..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void load(false)} />}
      {!loading && !error && (data?.length ?? 0) === 0 && (
        <p className="text-sm text-muted-foreground">No active calls right now.</p>
      )}
      <div className="grid gap-4">
        {(Array.isArray(data) ? data : []).map((call) => (
          <Card key={call.id}>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-lg">{call.campaignName || "Unassigned campaign"}</CardTitle>
              <Badge>{call.conversationState || call.status}</Badge>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              <p>
                Agent {call.agentName || call.agentId} · {call.direction} · {call.phoneNumber || "hidden"}
              </p>
              <p>
                Duration {call.durationSeconds ?? 0}s · State {call.conversationState || call.status} ·
                Tool {call.currentAction || "none"} · Health {call.callHealth || "unknown"}
              </p>
              {call.activeProviders && (
                <p>
                  Providers STT {String(call.activeProviders.stt || "n/a")} · TTS{" "}
                  {String(call.activeProviders.tts || "n/a")} · LLM {String(call.activeProviders.llm || "n/a")}
                </p>
              )}
              {call.agentVersionId && <p>Agent version {call.agentVersionId}</p>}
              {call.recoveryStatus && <p>Recovery {call.recoveryStatus}</p>}
              {call.routingReason && <p>Routing {call.routingReason}</p>}
              {call.latestHandoffStatus && <p>Handoff {call.latestHandoffStatus}</p>}
              {call.latestEvent && <p>Latest event {call.latestEvent}</p>}
              {call.transcript && (
                <p className="line-clamp-4 whitespace-pre-wrap text-foreground">{call.transcript}</p>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
