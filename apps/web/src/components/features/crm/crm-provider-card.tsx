"use client";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { CrmIntegration } from "@/types";

interface CrmProviderCardProps {
  integration: CrmIntegration;
  busy?: boolean;
  onConnect?: (provider: string) => void;
  onDisconnect?: (provider: string) => void;
}

export function CrmProviderCard({
  integration,
  busy = false,
  onConnect,
  onDisconnect,
}: CrmProviderCardProps) {
  const statusLabel = integration.configurationRequired
    ? "Configuration required"
    : integration.isConnected
      ? "Connected"
      : "Disconnected";
  const statusVariant = integration.configurationRequired
    ? "destructive"
    : integration.isConnected
      ? "success"
      : "outline";

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <CardTitle className="text-lg">{integration.name}</CardTitle>
          <Badge variant={statusVariant}>{statusLabel}</Badge>
        </div>
        <CardDescription>CRM</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {integration.configurationRequired ? (
          <p className="text-sm text-muted-foreground">
            Add {integration.name} OAuth credentials in environment configuration before connecting.
          </p>
        ) : integration.isConnected ? (
          <p className="text-sm text-muted-foreground">
            {integration.providerAccountId
              ? `Account ${integration.providerAccountId}`
              : `Connected ${integration.name} workspace.`}
            {integration.connectedAt
              ? ` Last connected ${new Date(integration.connectedAt).toLocaleString()}.`
              : ""}
          </p>
        ) : (
          <p className="text-sm text-muted-foreground">
            Connect {integration.name} to match callers and sync completed call intelligence.
          </p>
        )}
        {integration.isConnected ? (
          <Button
            variant="outline"
            size="sm"
            disabled={busy || integration.configurationRequired}
            onClick={() => onDisconnect?.(integration.provider)}
          >
            Disconnect
          </Button>
        ) : (
          <Button
            size="sm"
            disabled={busy || integration.configurationRequired}
            onClick={() => onConnect?.(integration.provider)}
          >
            Connect
          </Button>
        )}
      </CardContent>
    </Card>
  );
}
