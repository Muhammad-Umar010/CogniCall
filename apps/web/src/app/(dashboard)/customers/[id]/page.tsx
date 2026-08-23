"use client";

import { useCallback } from "react";
import { useParams } from "next/navigation";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { getCustomerContext } from "@/lib/api/services/customers";

export default function Customer360Page() {
  const params = useParams<{ id: string }>();
  const fetchContext = useCallback((token: string) => getCustomerContext(token, params.id), [params.id]);
  const { data, loading, error, refresh } = useAsyncQuery(fetchContext);

  return (
    <div>
      <PageHeader
        title={data?.customer.display_name || data?.customer.phone_number || "Customer 360"}
        description="Lifecycle, preferences, memory, journeys, follow-ups, and interaction timeline."
      />
      {loading && <LoadingState message="Loading customer context..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {data && (
        <div className="grid gap-4">
          <div className="grid gap-4 md:grid-cols-3">
            <Card>
              <CardHeader>
                <CardTitle>Identity</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-sm text-muted-foreground">
                <p>{data.customer.phone_number}</p>
                <p>{data.customer.email || "No email"}</p>
                <div>
                  Lifecycle <Badge variant="secondary">{data.lifecycle.state}</Badge>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Preferences</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-sm text-muted-foreground">
                <p>Channel {data.preferences.preferred_channel || "sms"}</p>
                <p>SMS {data.preferences.sms_enabled ? "enabled" : "disabled"}</p>
                <p>Opted out {data.preferences.opted_out ? "yes" : "no"}</p>
                <p>Do not contact {data.preferences.do_not_contact ? "yes" : "no"}</p>
                <p>
                  Quiet hours {data.preferences.quiet_hours_start || "none"}–
                  {data.preferences.quiet_hours_end || "none"}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Unresolved</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-sm text-muted-foreground">
                {data.unresolved_objectives.length === 0 && <p>No open objectives.</p>}
                {data.unresolved_objectives.map((item) => (
                  <p key={item}>{item}</p>
                ))}
                {data.next_action && (
                  <p>
                    Next {data.next_action.action} ({data.next_action.when})
                  </p>
                )}
              </CardContent>
            </Card>
          </div>
          <Card>
            <CardHeader>
              <CardTitle>Memory</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              {data.memories.length === 0 && <p className="text-muted-foreground">No stored memory.</p>}
              {data.memories.map((memory) => (
                <div key={memory.id}>
                  <Badge variant={memory.is_verified ? "default" : "outline"}>{memory.source_kind}</Badge>{" "}
                  {memory.key}: {memory.value}
                </div>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Journeys</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-sm text-muted-foreground">
              {data.journeys.length === 0 && <p>No journeys.</p>}
              {data.journeys.map((journey) => (
                <div key={journey.id} className="space-y-1">
                  <p>
                    {journey.journey_type} · {journey.status} · step {journey.current_step} ·{" "}
                    {journey.current_objective || journey.next_action || "no objective"}
                    {journey.scheduled_at ? ` · scheduled ${journey.scheduled_at}` : ""}
                    {journey.error_information ? ` · ${journey.error_information}` : ""}
                  </p>
                  {(journey.steps ?? []).map((step) => (
                    <p key={`${journey.id}-${step.sequence}`}>
                      Step {step.sequence} {step.tool_id || step.step_type} {step.status}
                      {step.error_information ? ` · ${step.error_information}` : ""}
                    </p>
                  ))}
                </div>
              ))}
            </CardContent>
          </Card>
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Calls</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm text-muted-foreground">
                {data.calls.length === 0 && <p>No calls.</p>}
                {data.calls.map((call) => (
                  <p key={call.id}>
                    {call.status}
                    {call.direction ? ` · ${call.direction}` : ""}
                    {call.disposition ? ` · ${call.disposition}` : ""}
                  </p>
                ))}
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>CRM</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm text-muted-foreground">
                {(data.contacts ?? []).length === 0 && <p>No campaign contacts.</p>}
                {(data.contacts ?? []).map((contact) => (
                  <p key={contact.id}>
                    {contact.name || contact.id} · {contact.status}
                    {contact.last_outcome ? ` · ${contact.last_outcome}` : ""}
                  </p>
                ))}
              </CardContent>
            </Card>
          </div>
          {(data.workflows ?? []).length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Workflows</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm text-muted-foreground">
                {data.workflows?.map((workflow) => (
                  <p key={workflow.id}>
                    {workflow.workflow_type} · {workflow.status}
                    {workflow.outcome ? ` · ${workflow.outcome}` : ""}
                  </p>
                ))}
              </CardContent>
            </Card>
          )}
          <Card>
            <CardHeader>
              <CardTitle>Follow-ups</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              {data.followups.length === 0 && <p>No follow-ups.</p>}
              {data.followups.map((item) => (
                <p key={item.id}>
                  {item.status} · {item.channel} · {item.objective}
                  {item.block_reason ? ` · blocked ${item.block_reason}` : ""}
                </p>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Timeline</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              {data.timeline.length === 0 && <p>No recorded interactions.</p>}
              {data.timeline.map((item) => (
                <p key={item.id}>
                  {item.created_at} · {item.event_type}
                  {item.channel ? ` · ${item.channel}` : ""}
                  {item.outcome ? ` · ${item.outcome}` : ""}
                </p>
              ))}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
