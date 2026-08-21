import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";
import { toCallCrm, toCrmIntegration } from "@/lib/api/transform";
import type { CallCrm, CrmIntegration } from "@/types";

export async function listCrmIntegrations(token: string): Promise<CrmIntegration[]> {
  const data = await api.get<unknown[] | { message: string }>(API_ENDPOINTS.CRM.INTEGRATIONS, {
    token,
  });
  const items = assertNotStub<unknown[]>(data);
  return items.map((item) => toCrmIntegration(item as Record<string, unknown>));
}

export async function startCrmConnect(
  token: string,
  provider: string
): Promise<{ status: string; authorizationUrl?: string; message?: string }> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.CRM.CONNECT(provider),
    { token }
  );
  const raw = assertNotStub<Record<string, unknown>>(data);
  return {
    status: String(raw.status ?? ""),
    authorizationUrl: raw.authorization_url ? String(raw.authorization_url) : undefined,
    message: raw.message ? String(raw.message) : undefined,
  };
}

export async function disconnectCrm(token: string, provider: string): Promise<CrmIntegration> {
  const data = await api.post<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.CRM.DISCONNECT(provider),
    undefined,
    { token }
  );
  return toCrmIntegration(assertNotStub<Record<string, unknown>>(data));
}

export async function getCallCrm(token: string, callId: string): Promise<CallCrm> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.CALLS.CRM(callId),
    { token }
  );
  return toCallCrm(assertNotStub<Record<string, unknown>>(data));
}

export async function syncCallCrm(
  token: string,
  callId: string,
  options: { force?: boolean; provider?: string } = {}
): Promise<void> {
  const search = new URLSearchParams();
  if (options.force) search.set("force", "true");
  if (options.provider) search.set("provider", options.provider);
  const query = search.toString();
  const path = `${API_ENDPOINTS.CALLS.CRM_SYNC(callId)}${query ? `?${query}` : ""}`;
  const data = await api.post<Record<string, unknown> | { message: string }>(path, undefined, {
    token,
  });
  assertNotStub(data);
}
