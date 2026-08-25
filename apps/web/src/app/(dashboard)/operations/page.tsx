"use client";

import { useCallback } from "react";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useAsyncQuery } from "@/hooks/use-async-query";
import {
  getOperationsOverview,
  listCircuits,
  listProviderHealth,
  listKnowledgeGaps,
} from "@/lib/api/services/reliability";
import { getExecutionStatistics } from "@/lib/api/services/execution";
import { getCustomerStatistics } from "@/lib/api/services/customers";
import { ROUTES } from "@/lib/constants";
import Link from "next/link";

function statusVariant(status: string) {
  if (status === "healthy" || status === "closed") return "default" as const;
  if (status === "degraded" || status === "recovering" || status === "half_open") return "secondary" as const;
  if (status === "configuration_required" || status === "unknown") return "outline" as const;
  return "destructive" as const;
}

export default function OperationsPage() {
  const fetchAll = useCallback(async (token: string) => {
    const [overview, circuits, providers, gaps, execution, customers] = await Promise.all([
      getOperationsOverview(token),
      listCircuits(token),
      listProviderHealth(token),
      listKnowledgeGaps(token),
      getExecutionStatistics(token).catch(() => null),
      getCustomerStatistics(token).catch(() => null),
    ]);
    return { overview, circuits, providers, gaps, execution, customers };
  }, []);
  const { data, loading, error, refresh } = useAsyncQuery(fetchAll);

  return (
    <div>
      <PageHeader
        title="Operations"
        description="Production health for voice reliability, providers, campaign queues, and autonomous business workflows. Status is observed, never simulated."
      />
      {loading && <LoadingState message="Loading operations..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {data && (
        <div className="grid gap-4">
          <Card>
            <CardHeader>
              <CardTitle>System</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              {data.overview.system.map((item) => (
                <Badge key={item.name} variant={statusVariant(item.status)}>
                  {item.name}: {item.status}
                </Badge>
              ))}
            </CardContent>
          </Card>
          <div className="grid gap-4 md:grid-cols-3">
            <Card>
              <CardHeader>
                <CardTitle>Voice</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-sm text-muted-foreground">
                <p>Active calls {String(data.overview.voice.active_calls ?? 0)}</p>
                <p>Calls last hour {String(data.overview.voice.calls_last_hour ?? 0)}</p>
                <p>Calls today {String(data.overview.voice.calls_today ?? 0)}</p>
                <p>Failed calls {String(data.overview.voice.failed_calls ?? 0)}</p>
                <p>Average duration {String(data.overview.voice.average_duration_seconds ?? "unavailable")}</p>
                <p>STT failures {String(data.overview.voice.stt_failures ?? 0)}</p>
                <p>TTS failures {String(data.overview.voice.tts_failures ?? 0)}</p>
                <p>LLM failures {String(data.overview.voice.llm_failures ?? 0)}</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Campaigns</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-sm text-muted-foreground">
                <p>Queued {String(data.overview.campaigns.queued ?? 0)}</p>
                <p>Calling {String(data.overview.campaigns.calling ?? 0)}</p>
                <p>Completed {String(data.overview.campaigns.completed ?? 0)}</p>
                <p>Retrying {String(data.overview.campaigns.retrying ?? 0)}</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Reliability</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-sm text-muted-foreground">
                <p>Open circuits {String(data.overview.reliability.open_circuits ?? 0)}</p>
                <p>Provider failures {String(data.overview.reliability.provider_failures ?? 0)}</p>
                <p>Recoveries {String(data.overview.reliability.recovery_events ?? 0)}</p>
              </CardContent>
            </Card>
          </div>
          {data.overview.metrics && (
            <Card>
              <CardHeader>
                <CardTitle>Process metrics</CardTitle>
              </CardHeader>
              <CardContent className="grid gap-2 text-sm text-muted-foreground md:grid-cols-4">
                <p>Calls started {String(data.overview.metrics.calls_started ?? 0)}</p>
                <p>Calls failed {String(data.overview.metrics.calls_failed ?? 0)}</p>
                <p>STT failures {String(data.overview.metrics.stt_failures ?? 0)}</p>
                <p>TTS failures {String(data.overview.metrics.tts_failures ?? 0)}</p>
                <p>LLM failures {String(data.overview.metrics.llm_failures ?? 0)}</p>
                <p>Tool failures {String(data.overview.metrics.tool_failures ?? 0)}</p>
                <p>Campaign retries {String(data.overview.metrics.campaign_retries ?? 0)}</p>
                <p>Workflows recovered {String(data.overview.metrics.workflows_recovered ?? 0)}</p>
              </CardContent>
            </Card>
          )}
          <Card>
            <CardHeader>
              <CardTitle>Providers</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {data.providers.length === 0 && (
                <p className="text-sm text-muted-foreground">No provider health samples yet.</p>
              )}
              {data.providers.map((provider) => (
                <div key={`${provider.category}-${provider.provider}`} className="flex items-center justify-between text-sm">
                  <span>
                    {provider.category} / {provider.provider}
                  </span>
                  <Badge variant={statusVariant(provider.status)}>{provider.status}</Badge>
                </div>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Circuit breakers</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {data.circuits.length === 0 && (
                <p className="text-sm text-muted-foreground">All dependencies closed or unused.</p>
              )}
              {data.circuits.map((circuit) => (
                <div key={circuit.dependency} className="flex items-center justify-between text-sm">
                  <span>{circuit.dependency}</span>
                  <Badge variant={statusVariant(circuit.state)}>{circuit.state}</Badge>
                </div>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Knowledge gaps</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {data.gaps.length === 0 && (
                <p className="text-sm text-muted-foreground">No unanswered knowledge queries recorded.</p>
              )}
              {data.gaps.map((gap) => (
                <p key={gap.id} className="text-sm">
                  {gap.reason}: {gap.query} ({gap.occurrenceCount})
                </p>
              ))}
            </CardContent>
          </Card>
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Workforce</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-sm text-muted-foreground">
                <p>Active agents {String(data.overview.workforce?.active_agents ?? 0)}</p>
                <p>Active campaigns {String(data.overview.workforce?.active_campaigns ?? 0)}</p>
                <p>Active calls {String(data.overview.workforce?.active_calls ?? 0)}</p>
                <p>Completed calls {String(data.overview.workforce?.completed_calls ?? 0)}</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Quality</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-sm text-muted-foreground">
                <p>Average quality {String(data.overview.quality?.average_quality ?? "unavailable")}</p>
                <p>Resolution {String(data.overview.quality?.resolution_rate ?? "unavailable")}</p>
                <p>Accuracy {String(data.overview.quality?.accuracy ?? "unavailable")}</p>
                <p>Sentiment {String(data.overview.quality?.sentiment ?? "unavailable")}</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Problems</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-sm text-muted-foreground">
                <p>Active incidents {String(data.overview.problems?.active_incidents ?? 0)}</p>
                <p>Knowledge gaps {String(data.overview.problems?.knowledge_gaps ?? 0)}</p>
                <p>Tool failures {String(data.overview.problems?.tool_failures ?? 0)}</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Optimization & cost</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-sm text-muted-foreground">
                <p>Recommendations {String(data.overview.optimization?.recommendations ?? 0)}</p>
                <p>Applied {String(data.overview.optimization?.applied ?? 0)}</p>
                <p>Experiments {String(data.overview.optimization?.experiments ?? 0)}</p>
                <p>Rollbacks {String(data.overview.optimization?.rollbacks ?? 0)}</p>
                <p>
                  Cost mode {String(data.overview.cost?.pricing_mode ?? "unavailable")} · total{" "}
                  {String(data.overview.cost?.total_cost ?? "unavailable")}
                </p>
              </CardContent>
            </Card>
          </div>
          {data.execution && (
            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <CardTitle>Autonomous execution</CardTitle>
                <Link href={ROUTES.OPERATIONS_WORKFLOWS} className="text-sm text-primary">
                  View workflows
                </Link>
              </CardHeader>
              <CardContent className="grid gap-2 text-sm text-muted-foreground md:grid-cols-4">
                <p>Active {data.execution.counts.active}</p>
                <p>Waiting {data.execution.counts.waiting}</p>
                <p>Retrying {data.execution.counts.retrying}</p>
                <p>Completed {data.execution.counts.completed}</p>
                <p>Failed {data.execution.counts.failed}</p>
                <p>Autonomous resolution rate {Math.round(data.execution.autonomous_resolution_rate * 100)}%</p>
                <p>Action success rate {Math.round(data.execution.action_success_rate * 100)}%</p>
                <p>Recovery rate {Math.round(data.execution.recovery_rate * 100)}%</p>
                <p>Human dependency rate {Math.round(data.execution.human_dependency_rate * 100)}%</p>
              </CardContent>
            </Card>
          )}
          {data.customers && (
            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <CardTitle>Customer journeys</CardTitle>
                <Link href={ROUTES.CUSTOMERS} className="text-sm text-primary">
                  View customers
                </Link>
              </CardHeader>
              <CardContent className="grid gap-2 text-sm text-muted-foreground md:grid-cols-4">
                <p>Customers {data.customers.customers}</p>
                <p>Blocked communications {data.customers.blocked_communications}</p>
                <p>Journey completion {Math.round(data.customers.journey_completion_rate * 100)}%</p>
                <p>Follow-up success {Math.round(data.customers.followup_success_rate * 100)}%</p>
                <p>Unresolved customers {Math.round(data.customers.unresolved_customer_rate * 100)}%</p>
                <p>Lifecycle conversion {Math.round(data.customers.lifecycle_conversion_rate * 100)}%</p>
                <p>Active journeys {(data.customers.active_journeys ?? []).length}</p>
                <p>Upcoming follow-ups {(data.customers.upcoming_followups ?? []).length}</p>
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
