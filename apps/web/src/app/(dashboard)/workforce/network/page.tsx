"use client";

import { useCallback } from "react";
import Link from "next/link";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { getWorkforceDashboard, listWorkforces } from "@/lib/api/services/workforce";
import { ROUTES } from "@/lib/constants";

export default function WorkforceNetworkPage() {
  const fetchData = useCallback(async (token: string) => {
    const workforces = await listWorkforces(token);
    const first = workforces.items?.[0];
    const dashboard = await getWorkforceDashboard(token, first ? String(first.id) : undefined);
    return { workforces, dashboard, workforceId: first ? String(first.id) : null };
  }, []);
  const { data, loading, error, refresh } = useAsyncQuery(fetchData);

  return (
    <div>
      <PageHeader
        title="Agent network"
        description="Capabilities, handoff relationships, and workflow connections across the AI workforce."
      />
      {loading && <LoadingState message="Loading agent network..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {!loading && data && (
        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Agents</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {(data.dashboard.agents ?? []).length === 0 && (
                <p className="text-sm text-muted-foreground">No workforce agents yet.</p>
              )}
              {(data.dashboard.agents ?? []).map((agent) => (
                <div key={agent.agent_id} className="rounded-md border p-3">
                  <div className="flex items-center justify-between">
                    <p className="font-medium">{agent.name}</p>
                    <Badge>{agent.status}</Badge>
                  </div>
                  <p className="text-sm text-muted-foreground">
                    {(agent.capabilities || []).join(", ") || "No capabilities"} · util {agent.utilization}%
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Handoffs and workflows</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {(data.dashboard.network ?? []).length === 0 && (
                <p className="text-sm text-muted-foreground">No published workflow relationships yet.</p>
              )}
              {(data.dashboard.network ?? []).map((edge, index) => (
                <p key={`${edge.workflow}-${index}`} className="text-sm">
                  {String(edge.from)} → {String(edge.to)}
                  <span className="ml-2 text-muted-foreground">{edge.workflow}</span>
                </p>
              ))}
              {data.workforceId && (
                <Button asChild variant="outline">
                  <Link href={ROUTES.WORKFORCE_DETAIL(data.workforceId)}>Manage workflows</Link>
                </Button>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
