"use client";

import { useCallback, useState } from "react";
import { PageHeader } from "@/components/shared/page-header";
import { BackendPendingBanner, ErrorState } from "@/components/shared/status-states";
import { IntegrationCard } from "@/components/features/integrations/integration-card";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useAuthStore } from "@/store/auth-store";
import {
  connectIntegration,
  disconnectIntegration,
  listIntegrations,
} from "@/lib/api/services/tenants";
import { ApiError } from "@/lib/api/errors";
import { toast } from "@/hooks/use-toast";

export default function IntegrationsPage() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const [actionLoading, setActionLoading] = useState<string | null>(null);

  const fetchIntegrations = useCallback((token: string) => listIntegrations(token), []);
  const { data, loading, error, backendPending, refresh } = useAsyncQuery(fetchIntegrations);

  const handleConnect = async (provider: string) => {
    if (!accessToken) return;
    setActionLoading(provider);
    try {
      await connectIntegration(accessToken, provider, {});
      toast({ title: "Integration connected", description: `${provider} is now connected.` });
      await refresh();
    } catch (err) {
      toast({
        title: "Connection failed",
        description: err instanceof ApiError ? err.message : "Please try again.",
        variant: "destructive",
      });
    } finally {
      setActionLoading(null);
    }
  };

  const handleDisconnect = async (provider: string) => {
    if (!accessToken) return;
    setActionLoading(provider);
    try {
      await disconnectIntegration(accessToken, provider);
      toast({ title: "Integration disconnected", description: `${provider} has been disconnected.` });
      await refresh();
    } catch (err) {
      toast({
        title: "Disconnect failed",
        description: err instanceof ApiError ? err.message : "Please try again.",
        variant: "destructive",
      });
    } finally {
      setActionLoading(null);
    }
  };

  return (
    <div>
      <PageHeader
        title="Integrations"
        description="Connect CRM and telephony providers."
      />

      {backendPending && (
        <div className="mb-6">
          <BackendPendingBanner feature="Integrations API" message={error ?? undefined} />
        </div>
      )}

      {error && !backendPending && (
        <ErrorState message={error} onRetry={() => void refresh()} />
      )}

      {(backendPending || !error) && (
        <>
          {loading ? (
            <p className="text-sm text-muted-foreground">Loading integrations...</p>
          ) : (data ?? []).length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No integrations available yet.
            </p>
          ) : (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {(data ?? []).map((integration) => (
                <IntegrationCard
                  key={integration.provider}
                  name={integration.name}
                  category={integration.category}
                  description={
                    integration.lastSyncedAt
                      ? `Last synced: ${new Date(integration.lastSyncedAt).toLocaleString()}`
                      : `Connect ${integration.name} to your CogniCall workspace.`
                  }
                  isConnected={integration.isConnected}
                  onConnect={
                    integration.isConnected || actionLoading === integration.provider
                      ? undefined
                      : () => handleConnect(integration.provider)
                  }
                  onDisconnect={
                    !integration.isConnected || actionLoading === integration.provider
                      ? undefined
                      : () => handleDisconnect(integration.provider)
                  }
                />
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
