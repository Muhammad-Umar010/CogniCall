"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { PageHeader } from "@/components/shared/page-header";
import { BackendPendingBanner, ErrorState } from "@/components/shared/status-states";
import { CallList, CallListPagination } from "@/components/features/calls/call-list";
import { OutboundCallDialog } from "@/components/features/calls/outbound-call-dialog";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useCallEvents } from "@/hooks/use-call-events";
import { useAuthStore } from "@/store/auth-store";
import { listAgents } from "@/lib/api/services/agents";
import { listCalls } from "@/lib/api/services/calls";
import { getTelephonyStatus } from "@/lib/api/services/telephony";
import { CALL_DIRECTIONS, CALL_STATUSES } from "@/lib/constants";
import type { Call } from "@/types";

export default function CallsPage() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const tenantId = useAuthStore((s) => s.tenant?.id ?? s.user?.tenantId ?? null);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [direction, setDirection] = useState<string>("all");
  const [status, setStatus] = useState<string>("all");
  const [telephonyConfigured, setTelephonyConfigured] = useState(false);
  const [telephonyMissing, setTelephonyMissing] = useState<string[]>([]);

  const fetchCalls = useCallback(
    (token: string) =>
      listCalls(token, {
        page,
        pageSize: 20,
        direction: direction !== "all" ? (direction as Call["direction"]) : undefined,
        status: status !== "all" ? (status as Call["status"]) : undefined,
      }),
    [page, direction, status]
  );

  const fetchAgents = useCallback((token: string) => listAgents(token), []);

  const { data, loading, error, backendPending, refresh } = useAsyncQuery(fetchCalls);
  const { data: agentsData } = useAsyncQuery(fetchAgents);

  useCallEvents({
    tenantId,
    token: accessToken,
    enabled: Boolean(tenantId && accessToken),
    onEvent: (event) => {
      if (event.type.startsWith("call.")) {
        void refresh();
      }
    },
  });

  useEffect(() => {
    if (!accessToken) return;
    void getTelephonyStatus(accessToken).then((status) => {
      setTelephonyConfigured(status.configured);
      setTelephonyMissing(status.configurationRequired ?? []);
    });
  }, [accessToken]);

  const filteredCalls = useMemo(() => {
    if (!data?.items || !search.trim()) return data?.items ?? [];
    const q = search.toLowerCase();
    return data.items.filter(
      (call) =>
        call.id.toLowerCase().includes(q) ||
        call.phoneNumber?.toLowerCase().includes(q) ||
        call.agentId.toLowerCase().includes(q) ||
        call.providerCallId?.toLowerCase().includes(q)
    );
  }, [data?.items, search]);

  return (
    <div>
      <PageHeader
        title="Calls"
        description="Monitor live and historical call activity."
        action={
          accessToken ? (
            <OutboundCallDialog
              accessToken={accessToken}
              agents={agentsData?.items ?? []}
              telephonyConfigured={telephonyConfigured}
              onCreated={() => void refresh()}
            />
          ) : null
        }
      />

      {!telephonyConfigured && (
        <Alert className="mb-6 border-amber-200 bg-amber-50">
          <AlertTitle>Telephony not configured</AlertTitle>
          <AlertDescription>
            {telephonyMissing.length > 0
              ? `Missing: ${telephonyMissing.join(", ")}. Outbound and inbound PSTN calls require Twilio credentials.`
              : "Configure Twilio credentials to place or receive phone calls."}
          </AlertDescription>
        </Alert>
      )}

      {backendPending && (
        <div className="mb-6">
          <BackendPendingBanner feature="Calls API" message={error ?? undefined} />
        </div>
      )}
      <div className="mb-6 grid gap-4 md:grid-cols-4">
        <div className="space-y-2 md:col-span-2">
          <Label htmlFor="search">Search</Label>
          <Input
            id="search"
            placeholder="Search by phone, agent ID, or call ID..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="direction">Direction</Label>
          <Select value={direction} onValueChange={(v) => { setDirection(v); setPage(1); }}>
            <SelectTrigger id="direction">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All directions</SelectItem>
              {CALL_DIRECTIONS.map((d) => (
                <SelectItem key={d} value={d}>
                  {d.charAt(0).toUpperCase() + d.slice(1)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="space-y-2">
          <Label htmlFor="status">Status</Label>
          <Select value={status} onValueChange={(v) => { setStatus(v); setPage(1); }}>
            <SelectTrigger id="status">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All statuses</SelectItem>
              {CALL_STATUSES.map((s) => (
                <SelectItem key={s} value={s}>
                  {s.replace("_", " ")}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {error && !backendPending && (
        <ErrorState message={error} onRetry={() => void refresh()} />
      )}

      {(backendPending || !error) && (
        <>
          <CallList calls={filteredCalls} loading={loading} />
          {!backendPending && data && (
            <CallListPagination page={data.page} pages={data.pages} onPageChange={setPage} />
          )}
        </>
      )}
    </div>
  );
}
