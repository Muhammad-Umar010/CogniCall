"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { PageHeader } from "@/components/shared/page-header";
import { BackendPendingBanner, ErrorState } from "@/components/shared/status-states";
import { IntegrationCard } from "@/components/features/integrations/integration-card";
import { CrmProviderCard } from "@/components/features/crm/crm-provider-card";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useAuthStore } from "@/store/auth-store";
import {
  connectIntegration,
  disconnectIntegration,
  listIntegrations,
} from "@/lib/api/services/tenants";
import { disconnectCrm, listCrmIntegrations, startCrmConnect } from "@/lib/api/services/crm";
import { ApiError } from "@/lib/api/errors";
import { toast } from "@/hooks/use-toast";
import type { CrmIntegration } from "@/types";

const CRM_PROVIDERS = new Set(["hubspot", "salesforce"]);

export default function IntegrationsPage() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const [actionLoading, setActionLoading] = useState<string | null>(null);

  const fetchIntegrations = useCallback((token: string) => listIntegrations(token), []);
  const fetchCrm = useCallback((token: string) => listCrmIntegrations(token), []);
  const catalog = useAsyncQuery(fetchIntegrations);
  const crm = useAsyncQuery<CrmIntegration[]>(fetchCrm);

  const telephonyIntegrations = useMemo(
    () => (catalog.data ?? []).filter((item) => !CRM_PROVIDERS.has(item.provider)),
    [catalog.data]
  );

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const status = params.get("crm");
    if (status === "connected") {
      toast({ title: "CRM connected", description: "The CRM provider is now connected." });
    } else if (status === "error") {
      toast({
        title: "CRM connection failed",
        description: params.get("message") || "OAuth did not complete.",
        variant: "destructive",
      });
    }
  }, []);

  const handleConnect = async (provider: string) => {
    if (!accessToken) return;
    setActionLoading(provider);
    try {
      await connectIntegration(accessToken, provider, {});
      toast({ title: "Integration connected", description: `${provider} is now connected.` });
      await catalog.refresh();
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
      await catalog.refresh();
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

  const handleCrmConnect = async (provider: string) => {
    if (!accessToken) return;
    setActionLoading(provider);
    try {
      const result = await startCrmConnect(accessToken, provider);
      if (result.status === "configuration_required" || !result.authorizationUrl) {
        toast({
          title: "Configuration required",
          description: result.message || "CRM OAuth credentials are not configured.",
          variant: "destructive",
        });
        await crm.refresh();
        return;
      }
      window.location.assign(result.authorizationUrl);
    } catch (err) {
      toast({
        title: "CRM connection failed",
        description: err instanceof ApiError ? err.message : "Please try again.",
        variant: "destructive",
      });
    } finally {
      setActionLoading(null);
    }
  };

  const handleCrmDisconnect = async (provider: string) => {
    if (!accessToken) return;
    setActionLoading(provider);
    try {
      await disconnectCrm(accessToken, provider);
      toast({ title: "CRM disconnected", description: `${provider} has been disconnected.` });
      await crm.refresh();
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

  const crmPending = crm.backendPending;

  return (
    <div>
      <PageHeader
        title="Integrations"
        description="Connect CRM and telephony providers."
      />

      {catalog.backendPending && (
        <div className="mb-6">
          <BackendPendingBanner feature="Integrations API" message={catalog.error ?? undefined} />
        </div>
      )}

      {catalog.error && !catalog.backendPending && (
        <ErrorState message={catalog.error} onRetry={() => void catalog.refresh()} />
      )}

      <section className="mb-10">
        <h2 className="mb-4 text-lg font-semibold">CRM</h2>
        {crmPending && (
          <div className="mb-6">
            <BackendPendingBanner feature="CRM integrations" message={crm.error ?? undefined} />
          </div>
        )}
        {crm.error && !crm.backendPending && (
          <ErrorState message={crm.error} onRetry={() => void crm.refresh()} />
        )}
        {crm.loading ? (
          <p className="text-sm text-muted-foreground">Loading CRM integrations...</p>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {(crm.data ?? []).map((integration) => (
              <CrmProviderCard
                key={integration.provider}
                integration={integration}
                busy={actionLoading === integration.provider}
                onConnect={handleCrmConnect}
                onDisconnect={handleCrmDisconnect}
              />
            ))}
          </div>
        )}
      </section>

      {(catalog.backendPending || !catalog.error) && (
        <section>
          <h2 className="mb-4 text-lg font-semibold">Telephony and other providers</h2>
          {catalog.loading ? (
            <p className="text-sm text-muted-foreground">Loading integrations...</p>
          ) : telephonyIntegrations.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No telephony integrations available yet.
            </p>
          ) : (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {telephonyIntegrations.map((integration) => (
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
        </section>
      )}
    </div>
  );
}
