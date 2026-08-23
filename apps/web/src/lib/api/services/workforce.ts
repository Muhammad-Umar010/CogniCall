import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";

export interface WorkforceDashboard {
  health: { healthy: number; degraded: number; unavailable: number };
  workload: { active_calls: number; queued_calls: number; utilization: number };
  routing: { volume: number; success: number; handoffs: number };
  performance: { quality: number | null; resolution: number | null; sentiment: number | null };
  cost: { cost_per_call: number | null; cost_per_resolution: number | null };
  agents: Array<{
    workforce_id: string;
    agent_id: string;
    name: string;
    capabilities: string[];
    status: string;
    utilization: number;
    active_calls: number;
  }>;
  network: Array<{ from: unknown; to: unknown; workflow: string }>;
}

export async function listWorkforces(token: string): Promise<{ items: Array<Record<string, unknown>>; total: number }> {
  return assertNotStub(await api.get(API_ENDPOINTS.WORKFORCE.LIST, { token }));
}

export async function getWorkforceDashboard(token: string, workforceId?: string): Promise<WorkforceDashboard> {
  const suffix = workforceId ? `?workforce_id=${workforceId}` : "";
  return assertNotStub(await api.get(`${API_ENDPOINTS.WORKFORCE.DASHBOARD}${suffix}`, { token }));
}

export async function getWorkforceNetwork(token: string, workforceId: string): Promise<Record<string, unknown>> {
  return assertNotStub(await api.get(API_ENDPOINTS.WORKFORCE.NETWORK(workforceId), { token }));
}

export async function listWorkforceAgents(token: string, workforceId: string): Promise<Array<Record<string, unknown>>> {
  return assertNotStub(await api.get(API_ENDPOINTS.WORKFORCE.AGENTS(workforceId), { token }));
}

export async function listRoutingDecisions(
  token: string,
  workforceId: string
): Promise<Array<Record<string, unknown>>> {
  return assertNotStub(await api.get(API_ENDPOINTS.WORKFORCE.DECISIONS(workforceId), { token }));
}

export async function listWorkforceWorkflows(
  token: string,
  workforceId: string
): Promise<Array<Record<string, unknown>>> {
  return assertNotStub(await api.get(API_ENDPOINTS.WORKFORCE.WORKFLOWS(workforceId), { token }));
}

export async function getCallHandoffs(token: string, callId: string): Promise<Array<Record<string, unknown>>> {
  return assertNotStub(await api.get(API_ENDPOINTS.WORKFORCE.CALL_HANDOFFS(callId), { token }));
}

export async function getWorkforceAnalyticsDetail(
  token: string,
  workforceId: string
): Promise<Record<string, unknown>> {
  return assertNotStub(await api.get(API_ENDPOINTS.WORKFORCE.ANALYTICS(workforceId), { token }));
}
