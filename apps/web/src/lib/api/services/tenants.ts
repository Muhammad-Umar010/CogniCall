import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";
import { toSnakePayload, toTenant, toUser } from "@/lib/api/transform";
import type { Tenant, User } from "@/types";

export interface TenantMember {
  id: string;
  email: string;
  fullName: string;
  role: string;
  isActive: boolean;
}

export async function getCurrentTenant(token: string): Promise<Tenant> {
  const data = await api.get<Record<string, unknown> | { message: string }>("/tenants/me", { token });
  return toTenant(assertNotStub<Record<string, unknown>>(data));
}

export async function updateCurrentTenant(token: string, name: string): Promise<Tenant> {
  const data = await api.put<Record<string, unknown> | { message: string }>(
    "/tenants/me",
    { name },
    { token }
  );
  return toTenant(assertNotStub<Record<string, unknown>>(data));
}

export async function listTenantMembers(token: string): Promise<TenantMember[]> {
  const data = await api.get<unknown[] | { message: string }>("/tenants/me/members", { token });
  const items = assertNotStub<unknown[]>(data);
  return items.map((item) => {
    const raw = item as Record<string, unknown>;
    return {
      id: String(raw.id),
      email: String(raw.email),
      fullName: String(raw.full_name ?? ""),
      role: String(raw.role ?? "member"),
      isActive: Boolean(raw.is_active ?? true),
    };
  });
}

export async function inviteTenantMember(
  token: string,
  payload: { email: string; role: string }
): Promise<TenantMember> {
  const data = await api.post<Record<string, unknown> | { message: string }>(
    "/tenants/me/members/invite",
    payload,
    { token }
  );
  const raw = assertNotStub<Record<string, unknown>>(data);
  return {
    id: String(raw.id ?? ""),
    email: String(raw.email ?? payload.email),
    fullName: String(raw.full_name ?? ""),
    role: String(raw.role ?? payload.role),
    isActive: Boolean(raw.is_active ?? true),
  };
}

export async function updateCurrentUserProfile(
  token: string,
  payload: { fullName?: string; email?: string }
): Promise<User> {
  const data = await api.put<Record<string, unknown> | { message: string }>(
    "/users/me",
    toSnakePayload(payload),
    { token }
  );
  return toUser(assertNotStub<Record<string, unknown>>(data));
}

export interface IntegrationProvider {
  provider: string;
  name: string;
  category: string;
  isConnected: boolean;
  lastSyncedAt?: string;
}

export async function listIntegrations(token: string): Promise<IntegrationProvider[]> {
  const data = await api.get<unknown[] | { message: string }>("/integrations/", { token });
  const items = assertNotStub<unknown[]>(data);
  return items.map((item) => {
    const raw = item as Record<string, unknown>;
    return {
      provider: String(raw.provider ?? raw.id ?? ""),
      name: String(raw.name ?? raw.provider ?? ""),
      category: String(raw.category ?? "integration"),
      isConnected: Boolean(raw.is_connected ?? false),
      lastSyncedAt: raw.last_synced_at ? String(raw.last_synced_at) : undefined,
    };
  });
}

export async function connectIntegration(
  token: string,
  provider: string,
  credentials: Record<string, unknown>
): Promise<{ isConnected: boolean }> {
  const data = await api.post<Record<string, unknown> | { message: string }>(
    `/integrations/${provider}/connect`,
    { credentials },
    { token }
  );
  const raw = assertNotStub<Record<string, unknown>>(data);
  return { isConnected: Boolean(raw.is_connected ?? true) };
}

export async function disconnectIntegration(token: string, provider: string): Promise<void> {
  const data = await api.delete<{ message?: string }>(`/integrations/${provider}/disconnect`, {
    token,
  });
  if (data && typeof data === "object" && "message" in data) {
    assertNotStub(data);
  }
}
