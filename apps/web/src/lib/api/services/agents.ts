import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";
import { toAgent, toPaginated, toSnakePayload } from "@/lib/api/transform";
import type { Agent, PaginatedResponse } from "@/types";

export interface AgentCreatePayload {
  name: string;
  description?: string;
  voiceId?: string;
  systemPrompt?: string;
  language?: string;
  greeting?: string;
  personality?: string;
  conversationStyle?: string;
  speakingStyle?: string;
  responseBehavior?: string;
  interruptionSensitivity?: string;
  silenceTimeoutSeconds?: number;
  maxCallDurationSeconds?: number;
  operatingConfig?: Record<string, unknown>;
}

export interface AgentUpdatePayload extends Partial<AgentCreatePayload> {
  status?: Agent["status"];
  isActive?: boolean;
}

export async function listAgents(token: string): Promise<PaginatedResponse<Agent>> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.AGENTS.LIST,
    { token }
  );
  return toPaginated(assertNotStub<Record<string, unknown>>(data), toAgent);
}

export async function getAgent(token: string, id: string): Promise<Agent> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.AGENTS.GET(id),
    { token }
  );
  return toAgent(assertNotStub<Record<string, unknown>>(data));
}

export async function createAgent(token: string, payload: AgentCreatePayload): Promise<Agent> {
  const data = await api.post<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.AGENTS.CREATE,
    toSnakePayload(payload),
    { token }
  );
  return toAgent(assertNotStub<Record<string, unknown>>(data));
}

export async function updateAgent(
  token: string,
  id: string,
  payload: AgentUpdatePayload
): Promise<Agent> {
  const data = await api.put<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.AGENTS.UPDATE(id),
    toSnakePayload(payload),
    { token }
  );
  return toAgent(assertNotStub<Record<string, unknown>>(data));
}

export async function deleteAgent(token: string, id: string): Promise<void> {
  const data = await api.delete<{ message?: string }>(API_ENDPOINTS.AGENTS.DELETE(id), { token });
  if (data && typeof data === "object" && "message" in data) {
    assertNotStub(data);
  }
}

export async function deployAgent(
  token: string,
  id: string,
  phoneNumber?: string
): Promise<{ message?: string }> {
  const data = await api.post<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.AGENTS.DEPLOY(id),
    phoneNumber ? { phone_number: phoneNumber } : undefined,
    { token }
  );
  return assertNotStub<Record<string, unknown>>(data);
}

export async function publishAgent(token: string, id: string) {
  return assertNotStub(
    await api.post<Record<string, unknown>>(API_ENDPOINTS.AGENTS.PUBLISH(id), undefined, { token })
  );
}

export async function pauseAgent(token: string, id: string) {
  return assertNotStub(
    await api.post<Record<string, unknown>>(API_ENDPOINTS.AGENTS.PAUSE(id), undefined, { token })
  );
}

export async function getAgentPerformance(token: string, id: string) {
  return assertNotStub<Record<string, unknown>>(
    await api.get(API_ENDPOINTS.AGENTS.PERFORMANCE(id), { token })
  );
}
