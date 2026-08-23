"use client";

import { useCallback } from "react";
import { useParams } from "next/navigation";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useAsyncQuery } from "@/hooks/use-async-query";
import {
  getWorkforceAnalyticsDetail,
  listRoutingDecisions,
  listWorkforceAgents,
  listWorkforceWorkflows,
} from "@/lib/api/services/workforce";

export default function WorkforceDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const fetchData = useCallback(
    async (token: string) => {
      const [agents, decisions, workflows, analytics] = await Promise.all([
        listWorkforceAgents(token, id),
        listRoutingDecisions(token, id),
        listWorkforceWorkflows(token, id),
        getWorkforceAnalyticsDetail(token, id),
      ]);
      return { agents, decisions, workflows, analytics };
    },
    [id]
  );
  const { data, loading, error, refresh } = useAsyncQuery(fetchData);

  return (
    <div>
      <PageHeader title="Workforce operations" description="Routing, workflows, and agent utilization." />
      {loading && <LoadingState message="Loading workforce..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {!loading && data && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Agents</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {data.agents.map((agent) => (
                <div key={String(agent.agent_id)} className="rounded-md border p-3">
                  <p className="font-medium">{String(agent.agent_name || agent.agent_id)}</p>
                  <p className="text-sm text-muted-foreground">
                    {Array.isArray(agent.capabilities) ? agent.capabilities.join(", ") : "capabilities unset"}
                  </p>
                  <p className="text-sm text-muted-foreground">
                    Active {String(agent.active_calls ?? 0)} · availability {String(agent.availability)}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Routing decisions</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {data.decisions.length === 0 && <p className="text-sm text-muted-foreground">No routing decisions yet.</p>}
              {data.decisions.slice(0, 12).map((row) => (
                <div key={String(row.id)} className="text-sm">
                  <span className="font-medium">{String(row.intent || "unknown")}</span>
                  <span className="ml-2 text-muted-foreground">{String(row.routing_reason)}</span>
                  <Badge className="ml-2">{String(row.outcome)}</Badge>
                </div>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Workflows</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {data.workflows.length === 0 && <p className="text-sm text-muted-foreground">No workflows defined.</p>}
              {data.workflows.map((workflow) => (
                <div key={String(workflow.id)} className="rounded-md border p-3">
                  <p className="font-medium">{String(workflow.name)}</p>
                  <p className="text-sm text-muted-foreground">
                    {String(workflow.status)} · v{String(workflow.current_version)}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Analytics</CardTitle>
            </CardHeader>
            <CardContent className="text-sm text-muted-foreground">
              <p>Routing volume {String((data.analytics.routing_analytics as { routing_volume?: number } | undefined)?.routing_volume ?? 0)}</p>
              <p>Handoffs {String((data.analytics.routing_analytics as { handoff_count?: number } | undefined)?.handoff_count ?? 0)}</p>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
