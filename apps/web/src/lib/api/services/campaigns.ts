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
  campaignType?: string;
  status: string;
  agentId?: string;
  fallbackEnabled: boolean;
  fallbackPolicy?: string;
  maxConcurrentCalls?: number;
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
  attemptCount?: number;
  lastDisposition?: string;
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
  totalCalls?: number;
  attemptedCalls?: number;
  answeredCalls?: number;
  completedCalls?: number;
  failedCalls?: number;
  answerRate?: number;
  completionRate?: number;
  averageDuration?: number;
  activeCalls?: number;
  dispositions?: Record<string, number>;
  agentUtilization?: number;
}

export interface CampaignLiveStatus {
  campaignId: string;
  status: string;
  activeCalls: number;
  queuedContacts: number;
  callingContacts: number;
  completedContacts: number;
  failedContacts: number;
  withinCallingWindow: boolean;
  maxConcurrentCalls: number;
}

export interface LiveMonitoredCall {
  id: string;
  campaignId?: string;
  campaignName?: string;
  agentId: string;
  agentName?: string;
  status: string;
  direction: string;
  durationSeconds?: number;
  phoneNumber?: string;
  transcript?: string;
  currentAction?: string;
  conversationState?: string;
  latestEvent?: string;
  errorState?: string;
  agentVersionId?: string;
  experimentVariant?: string;
  recoveryStatus?: string;
  activeProviders?: Record<string, unknown>;
  callHealth?: string;
  latestHandoffStatus?: string;
  routingReason?: string;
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
    campaignType: raw.campaign_type ? String(raw.campaign_type) : undefined,
    status: String(raw.status ?? "draft"),
    agentId: raw.agent_id ? String(raw.agent_id) : undefined,
    fallbackEnabled: Boolean(raw.fallback_enabled),
    fallbackPolicy: raw.fallback_policy ? String(raw.fallback_policy) : undefined,
    maxConcurrentCalls: Number(raw.max_concurrent_calls ?? 1),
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
    attemptCount: Number(raw.attempt_count ?? 0),
    lastDisposition: raw.last_disposition ? String(raw.last_disposition) : undefined,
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
  action: "activate" | "start" | "pause" | "resume" | "archive" | "ready"
): Promise<Campaign> {
  const path =
    action === "activate"
      ? API_ENDPOINTS.CAMPAIGNS.ACTIVATE(id)
      : action === "start"
        ? API_ENDPOINTS.CAMPAIGNS.START(id)
        : action === "pause"
          ? API_ENDPOINTS.CAMPAIGNS.PAUSE(id)
          : action === "resume"
            ? API_ENDPOINTS.CAMPAIGNS.RESUME(id)
            : action === "ready"
              ? API_ENDPOINTS.CAMPAIGNS.READY(id)
              : API_ENDPOINTS.CAMPAIGNS.ARCHIVE(id);
  const data = await api.post<Record<string, unknown>>(path, undefined, { token });
  return toCampaign(assertNotStub(data));
}

export async function scheduleCampaign(token: string, id: string, scheduledStart: string) {
  const data = await api.post<Record<string, unknown>>(
    API_ENDPOINTS.CAMPAIGNS.SCHEDULE(id),
    { scheduled_start: scheduledStart },
    { token }
  );
  return toCampaign(assertNotStub(data));
}

export async function importCampaignContacts(token: string, campaignId: string, file: File) {
  const form = new FormData();
  form.append("file", file);
  const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  const response = await fetch(
    `${apiUrl}/api/v1${API_ENDPOINTS.CAMPAIGNS.CONTACTS_IMPORT(campaignId)}`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: form,
    }
  );
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error((body && (body.detail || body.message)) || "Import failed");
  }
  return assertNotStub(body);
}

export async function getCampaignLive(token: string, id: string): Promise<CampaignLiveStatus> {
  const raw = assertNotStub<Record<string, unknown>>(
    await api.get(API_ENDPOINTS.CAMPAIGNS.LIVE(id), { token })
  );
  return {
    campaignId: String(raw.campaign_id),
    status: String(raw.status),
    activeCalls: Number(raw.active_calls ?? 0),
    queuedContacts: Number(raw.queued_contacts ?? 0),
    callingContacts: Number(raw.calling_contacts ?? 0),
    completedContacts: Number(raw.completed_contacts ?? 0),
    failedContacts: Number(raw.failed_contacts ?? 0),
    withinCallingWindow: Boolean(raw.within_calling_window),
    maxConcurrentCalls: Number(raw.max_concurrent_calls ?? 1),
  };
}

export async function listLiveCalls(token: string): Promise<LiveMonitoredCall[]> {
  const data = assertNotStub<Array<Record<string, unknown>>>(
    await api.get(API_ENDPOINTS.CAMPAIGNS.LIVE_CALLS, { token })
  );
  return data.map((raw) => ({
    id: String(raw.id),
    campaignId: raw.campaign_id ? String(raw.campaign_id) : undefined,
    campaignName: raw.campaign_name ? String(raw.campaign_name) : undefined,
    agentId: String(raw.agent_id ?? ""),
    agentName: raw.agent_name ? String(raw.agent_name) : undefined,
    status: String(raw.status ?? ""),
    direction: String(raw.direction ?? ""),
    durationSeconds: raw.duration_seconds != null ? Number(raw.duration_seconds) : undefined,
    phoneNumber: raw.phone_number ? String(raw.phone_number) : undefined,
    transcript: raw.transcript ? String(raw.transcript) : undefined,
    currentAction: raw.current_action ? String(raw.current_action) : undefined,
    conversationState: raw.conversation_state ? String(raw.conversation_state) : undefined,
    latestEvent: raw.latest_event ? String(raw.latest_event) : undefined,
    errorState: raw.error_state ? String(raw.error_state) : undefined,
    agentVersionId: raw.agent_version_id ? String(raw.agent_version_id) : undefined,
    experimentVariant: raw.experiment_variant ? String(raw.experiment_variant) : undefined,
    recoveryStatus: raw.recovery_status ? String(raw.recovery_status) : undefined,
    activeProviders: (raw.active_providers as Record<string, unknown> | undefined) || undefined,
    callHealth: raw.call_health ? String(raw.call_health) : undefined,
    latestHandoffStatus: raw.latest_handoff_status ? String(raw.latest_handoff_status) : undefined,
    routingReason: raw.routing_reason ? String(raw.routing_reason) : undefined,
  }));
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
    totalCalls: Number(raw.total_calls ?? 0),
    attemptedCalls: Number(raw.attempted_calls ?? 0),
    answeredCalls: Number(raw.answered_calls ?? 0),
    completedCalls: Number(raw.completed_calls ?? 0),
    failedCalls: Number(raw.failed_calls ?? 0),
    answerRate: Number(raw.answer_rate ?? 0),
    completionRate: Number(raw.completion_rate ?? 0),
    averageDuration: Number(raw.average_duration ?? 0),
    activeCalls: Number(raw.active_calls ?? 0),
    dispositions: (raw.dispositions as Record<string, number>) || {},
    agentUtilization: Number(raw.agent_utilization ?? 0),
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
