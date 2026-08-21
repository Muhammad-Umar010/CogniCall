"use client";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { LoadingState } from "@/components/shared/status-states";
import type { CallCrm } from "@/types";

interface CallCrmPanelProps {
  crm: CallCrm | null;
  loading?: boolean;
  syncing?: boolean;
  error?: string | null;
  onSync?: () => void;
}

function statusVariant(status: string): "success" | "destructive" | "secondary" | "outline" {
  if (status === "completed") return "success";
  if (status === "failed") return "destructive";
  if (status === "processing" || status === "pending") return "secondary";
  return "outline";
}

export function CallCrmPanel({
  crm,
  loading = false,
  syncing = false,
  error = null,
  onSync,
}: CallCrmPanelProps) {
  if (loading) {
    return <LoadingState message="Loading CRM status..." />;
  }

  const connected = crm?.connectedProviders ?? [];
  const jobs = crm?.jobs ?? [];
  const latest = jobs[0];
  const contact = latest?.contact;

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between space-y-0">
        <CardTitle>CRM</CardTitle>
        {onSync && (
          <Button size="sm" variant="outline" disabled={syncing || connected.length === 0} onClick={onSync}>
            {syncing ? "Syncing..." : "Sync Now"}
          </Button>
        )}
      </CardHeader>
      <CardContent className="space-y-4">
        {error ? <p className="text-sm text-destructive">{error}</p> : null}

        <div className="space-y-1">
          <p className="text-sm font-medium">Connection</p>
          {connected.length > 0 ? (
            <p className="text-sm text-muted-foreground">
              Connected: {connected.map((provider) => provider).join(", ")}
            </p>
          ) : (
            <p className="text-sm text-muted-foreground">No CRM connected.</p>
          )}
        </div>

        <div className="space-y-1">
          <p className="text-sm font-medium">Matched contact</p>
          {contact?.externalContactId ? (
            <p className="text-sm text-muted-foreground">
              {contact.displayName || contact.externalContactId}
              {contact.externalContactType ? ` (${contact.externalContactType})` : ""}
              {contact.phoneNumber ? ` · ${contact.phoneNumber}` : ""}
            </p>
          ) : (
            <p className="text-sm text-muted-foreground">No CRM contact matched yet.</p>
          )}
        </div>

        <div className="space-y-2">
          <p className="text-sm font-medium">Sync status</p>
          {latest ? (
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={statusVariant(latest.status)}>
                  {latest.provider}: {latest.status.replace(/_/g, " ")}
                </Badge>
                {latest.completedAt && (
                  <span className="text-xs text-muted-foreground">
                    Last sync {new Date(latest.completedAt).toLocaleString()}
                  </span>
                )}
              </div>
              {latest.errorMessage && (
                <p className="text-sm text-destructive">{latest.errorMessage}</p>
              )}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">No CRM sync has been attempted for this call.</p>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
