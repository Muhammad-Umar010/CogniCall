"use client";

import { useCallback } from "react";
import Link from "next/link";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { listExecutionWorkflows } from "@/lib/api/services/execution";
import { ROUTES } from "@/lib/constants";

function durationLabel(started: string | null, completed: string | null, created: string) {
  const start = started || created;
  const end = completed || new Date().toISOString();
  const seconds = Math.max(0, (Date.parse(end) - Date.parse(start)) / 1000);
  return `${Math.round(seconds)}s`;
}

export default function OperationsWorkflowsPage() {
  const fetchData = useCallback(async (token: string) => listExecutionWorkflows(token), []);
  const { data, loading, error, refresh } = useAsyncQuery(fetchData);

  return (
    <div>
      <PageHeader
        title="Autonomous workflows"
        description="Business execution that continues after the call when needed. Outcomes are shown only after verification."
      />
      {loading && <LoadingState message="Loading workflows..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {data && (
        <Card>
          <CardHeader>
            <CardTitle>Workflow list</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {data.items.length === 0 && <p className="text-sm text-muted-foreground">No workflows yet.</p>}
            {data.items.map((workflow) => (
              <Link
                key={workflow.id}
                href={ROUTES.OPERATIONS_WORKFLOW_DETAIL(workflow.id)}
                className="block rounded-md border p-3"
              >
                <div className="flex items-center justify-between gap-2">
                  <p className="font-medium">{workflow.workflow_type}</p>
                  <Badge>{workflow.status}</Badge>
                </div>
                <p className="mt-1 text-sm text-muted-foreground">{workflow.customer_request}</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  Source {workflow.channel}
                  {workflow.contact_id ? ` · contact ${workflow.contact_id}` : ""}
                  {workflow.call_id ? ` · call ${workflow.call_id}` : ""}
                  {" · step "}
                  {workflow.current_step}
                  {" · "}
                  {durationLabel(workflow.started_at, workflow.completed_at, workflow.created_at)}
                  {workflow.outcome ? ` · ${workflow.outcome}` : ""}
                </p>
              </Link>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
