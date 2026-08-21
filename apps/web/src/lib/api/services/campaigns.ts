import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";
import { toPaginated, toSnakePayload } from "@/lib/api/transform";
import type { PaginatedResponse } from "@/types";

export interface Campaign {
  id: string;
  name: string;
  description?: string;
  industry?: string;
  country?: string;
  region?: string;
  language: string;
  timezone: string;
  mode: string;
  status: string;
  agentId?: string;
  fallbackEnabled: boolean;
  fallbackPolicy?: string;
  createdAt: string;
  updatedAt: string;
}

export interface CampaignContact {
  id: string;
  campaignId: string;
  name?: string;
  phoneNumber: string;
  email?: string;
  status: string;
  notes?: string;
}

export interface WorkforceAnalytics {
  eligibleCompletedCalls: number;
  autonomouslyResolved: number;
  unresolved: number;
  exceptionalFallback: number;
  customerAbandoned: number;
  technicalFailure: number;
  providerFailure: number;
  autonomousResolutionRate: number;
  campaignCount: number;
  activeCampaignCount: number;
  activeAgentCount: number;
}

export interface CampaignAnalytics {
  campaignId: string;
  eligibleCompletedCalls: number;
  autonomouslyResolved: number;
  unresolved: number;
  exceptionalFallback: number;
  autonomousResolutionRate: number;
  contactCount: number;
  knowledgeDocumentCount: number;
}

export interface AgentTool {
  toolId: string;
  name: string;
  description: string;
  category: string;
  enabled: boolean;
  requiresConfiguration: boolean;
}

function toCampaign(raw: Record<string, unknown>): Campaign {
  return {
    id: String(raw.id),
    name: String(raw.name),
    description: raw.description ? String(raw.description) : undefined,
    industry: raw.industry ? String(raw.industry) : undefined,
    country: raw.country ? String(raw.country) : undefined,
    region: raw.region ? String(raw.region) : undefined,
    language: String(raw.language ?? "en"),
    timezone: String(raw.timezone ?? "UTC"),
    mode: String(raw.mode ?? "both"),
    status: String(raw.status ?? "draft"),
    agentId: raw.agent_id ? String(raw.agent_id) : undefined,
    fallbackEnabled: Boolean(raw.fallback_enabled),
    fallbackPolicy: raw.fallback_policy ? String(raw.fallback_policy) : undefined,
    createdAt: String(raw.created_at ?? ""),
    updatedAt: String(raw.updated_at ?? ""),
  };
}

function toContact(raw: Record<string, unknown>): CampaignContact {
  return {
    id: String(raw.id),
    campaignId: String(raw.campaign_id ?? ""),
    name: raw.name ? String(raw.name) : undefined,
    phoneNumber: String(raw.phone_number ?? ""),
    email: raw.email ? String(raw.email) : undefined,
    status: String(raw.status ?? "pending"),
    notes: raw.notes ? String(raw.notes) : undefined,
  };
}

export async function listCampaigns(token: string): Promise<PaginatedResponse<Campaign>> {
  const data = await api.get<Record<string, unknown>>(API_ENDPOINTS.CAMPAIGNS.LIST, { token });
  return toPaginated(assertNotStub(data), toCampaign);
}

export async function getCampaign(token: string, id: string): Promise<Campaign> {
  const data = await api.get<Record<string, unknown>>(API_ENDPOINTS.CAMPAIGNS.GET(id), { token });
  return toCampaign(assertNotStub(data));
}

export async function createCampaign(
  token: string,
  payload: { name: string; description?: string; mode?: string; language?: string }
): Promise<Campaign> {
  const data = await api.post<Record<string, unknown>>(
    API_ENDPOINTS.CAMPAIGNS.CREATE,
    toSnakePayload(payload),
    { token }
  );
  return toCampaign(assertNotStub(data));
}

export async function updateCampaign(
  token: string,
  id: string,
  payload: Record<string, unknown>
): Promise<Campaign> {
  const data = await api.put<Record<string, unknown>>(
    API_ENDPOINTS.CAMPAIGNS.UPDATE(id),
    toSnakePayload(payload),
    { token }
  );
  return toCampaign(assertNotStub(data));
}

export async function setCampaignStatus(
  token: string,
  id: string,
  action: "activate" | "pause" | "archive"
): Promise<Campaign> {
  const path =
    action === "activate"
      ? API_ENDPOINTS.CAMPAIGNS.ACTIVATE(id)
      : action === "pause"
        ? API_ENDPOINTS.CAMPAIGNS.PAUSE(id)
        : API_ENDPOINTS.CAMPAIGNS.ARCHIVE(id);
  const data = await api.post<Record<string, unknown>>(path, undefined, { token });
  return toCampaign(assertNotStub(data));
}

export async function assignCampaignAgent(token: string, campaignId: string, agentId: string) {
  return assertNotStub(
    await api.post(API_ENDPOINTS.CAMPAIGNS.AGENTS(campaignId), { agent_id: agentId }, { token })
  );
}

export async function assignCampaignKnowledge(
  token: string,
  campaignId: string,
  documentId: string
) {
  return assertNotStub(
    await api.post(
      API_ENDPOINTS.CAMPAIGNS.KNOWLEDGE(campaignId),
      { document_id: documentId },
      { token }
    )
  );
}

export async function listCampaignKnowledge(token: string, campaignId: string) {
  return assertNotStub<Array<Record<string, unknown>>>(
    await api.get(API_ENDPOINTS.CAMPAIGNS.KNOWLEDGE(campaignId), { token })
  );
}

export async function listCampaignContacts(
  token: string,
  campaignId: string
): Promise<PaginatedResponse<CampaignContact>> {
  const data = await api.get<Record<string, unknown>>(
    API_ENDPOINTS.CAMPAIGNS.CONTACTS(campaignId),
    { token }
  );
  return toPaginated(assertNotStub(data), toContact);
}

export async function createCampaignContact(
  token: string,
  campaignId: string,
  payload: { name?: string; phoneNumber: string; email?: string }
): Promise<CampaignContact> {
  const data = await api.post<Record<string, unknown>>(
    API_ENDPOINTS.CAMPAIGNS.CONTACTS(campaignId),
    toSnakePayload(payload),
    { token }
  );
  return toContact(assertNotStub(data));
}

export async function getCampaignAnalytics(
  token: string,
  campaignId: string
): Promise<CampaignAnalytics> {
  const raw = assertNotStub<Record<string, unknown>>(
    await api.get(API_ENDPOINTS.CAMPAIGNS.ANALYTICS(campaignId), { token })
  );
  return {
    campaignId: String(raw.campaign_id),
    eligibleCompletedCalls: Number(raw.eligible_completed_calls ?? 0),
    autonomouslyResolved: Number(raw.autonomously_resolved ?? 0),
    unresolved: Number(raw.unresolved ?? 0),
    exceptionalFallback: Number(raw.exceptional_fallback ?? 0),
    autonomousResolutionRate: Number(raw.autonomous_resolution_rate ?? 0),
    contactCount: Number(raw.contact_count ?? 0),
    knowledgeDocumentCount: Number(raw.knowledge_document_count ?? 0),
  };
}

export async function getWorkforceAnalytics(token: string): Promise<WorkforceAnalytics> {
  const raw = assertNotStub<Record<string, unknown>>(
    await api.get(API_ENDPOINTS.ANALYTICS.WORKFORCE, { token })
  );
  return {
    eligibleCompletedCalls: Number(raw.eligible_completed_calls ?? 0),
    autonomouslyResolved: Number(raw.autonomously_resolved ?? 0),
    unresolved: Number(raw.unresolved ?? 0),
    exceptionalFallback: Number(raw.exceptional_fallback ?? 0),
    customerAbandoned: Number(raw.customer_abandoned ?? 0),
    technicalFailure: Number(raw.technical_failure ?? 0),
    providerFailure: Number(raw.provider_failure ?? 0),
    autonomousResolutionRate: Number(raw.autonomous_resolution_rate ?? 0),
    campaignCount: Number(raw.campaign_count ?? 0),
    activeCampaignCount: Number(raw.active_campaign_count ?? 0),
    activeAgentCount: Number(raw.active_agent_count ?? 0),
  };
}

export async function listAgentTools(token: string, agentId: string): Promise<AgentTool[]> {
  const data = assertNotStub<Array<Record<string, unknown>>>(
    await api.get(API_ENDPOINTS.TOOLS.AGENT(agentId), { token })
  );
  return data.map((raw) => ({
    toolId: String(raw.tool_id),
    name: String(raw.name),
    description: String(raw.description ?? ""),
    category: String(raw.category ?? ""),
    enabled: Boolean(raw.enabled),
    requiresConfiguration: Boolean(raw.requires_configuration),
  }));
}

export async function setAgentTool(
  token: string,
  agentId: string,
  toolId: string,
  enabled: boolean
): Promise<AgentTool> {
  const raw = assertNotStub<Record<string, unknown>>(
    await api.put(API_ENDPOINTS.TOOLS.AGENT_TOOL(agentId, toolId), { enabled }, { token })
  );
  return {
    toolId: String(raw.tool_id),
    name: String(raw.name),
    description: String(raw.description ?? ""),
    category: String(raw.category ?? ""),
    enabled: Boolean(raw.enabled),
    requiresConfiguration: Boolean(raw.requires_configuration),
  };
}
