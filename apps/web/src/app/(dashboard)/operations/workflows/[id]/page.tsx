"use client";

import { useCallback } from "react";
import { useParams } from "next/navigation";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { getExecutionWorkflow } from "@/lib/api/services/execution";

function glyph(status: string) {
  if (status === "verified" || status === "completed") return "✓";
  if (status === "retrying" || status === "running" || status === "waiting") return "⟳";
  if (status === "failed" || status === "verification_failed") return "!";
  return "○";
}

export default function OperationsWorkflowDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const fetchData = useCallback((token: string) => getExecutionWorkflow(token, id), [id]);
  const { data, loading, error, refresh } = useAsyncQuery(fetchData);

  return (
    <div>
      <PageHeader title="Workflow execution" description="Plan, verified steps, retries, and final outcome." />
      {loading && <LoadingState message="Loading workflow..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {data && (
        <div className="grid gap-4">
          <Card>
            <CardHeader>
              <CardTitle>Customer request</CardTitle>
            </CardHeader>
            <CardContent>
              <p>{data.customer_request}</p>
              <div className="mt-2 flex flex-wrap gap-2">
                <Badge>{data.status}</Badge>
                <Badge variant="secondary">{data.workflow_type}</Badge>
                {data.recovered && <Badge variant="outline">recovered</Badge>}
                {data.human_intervened && <Badge variant="destructive">human involved</Badge>}
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>AI plan</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {(data.steps || []).map((step) => (
                <div key={step.id} className="rounded-md border p-3 text-sm">
                  <p className="font-medium">
                    Step {step.sequence} {glyph(step.status)} {step.tool_id || step.step_type}
                  </p>
                  <p className="text-muted-foreground">
                    {step.status}
                    {step.verification_status ? ` · verification ${step.verification_status}` : ""}
                    {step.retry_count ? ` · retries ${step.retry_count}` : ""}
                  </p>
                  {step.error_information && (
                    <p className="text-destructive">{step.error_information}</p>
                  )}
                  {step.started_at && (
                    <p className="text-xs text-muted-foreground">
                      {step.started_at}
                      {step.completed_at ? ` → ${step.completed_at}` : ""}
                    </p>
                  )}
                </div>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Final outcome</CardTitle>
            </CardHeader>
            <CardContent>
              <p>{data.outcome || data.status}</p>
              {data.error_information && <p className="text-destructive">{data.error_information}</p>}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
