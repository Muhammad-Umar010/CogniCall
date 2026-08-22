import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";

export async function getQualitySummary(
  token: string,
  params?: { agentId?: string; campaignId?: string }
): Promise<Record<string, unknown>> {
  const query = new URLSearchParams();
  if (params?.agentId) query.set("agent_id", params.agentId);
  if (params?.campaignId) query.set("campaign_id", params.campaignId);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return assertNotStub(
    await api.get(`${API_ENDPOINTS.RELIABILITY.QUALITY_SUMMARY}${suffix}`, { token })
  );
}

export async function getAgentPerformanceDetail(
  token: string,
  agentId: string
): Promise<Record<string, unknown>> {
  return assertNotStub(
    await api.get(API_ENDPOINTS.RELIABILITY.AGENT_PERFORMANCE_DETAIL(agentId), { token })
  );
}

export async function getCampaignIntelligence(
  token: string,
  campaignId: string
): Promise<Record<string, unknown>> {
  return assertNotStub(
    await api.get(API_ENDPOINTS.RELIABILITY.CAMPAIGN_INTELLIGENCE(campaignId), { token })
  );
}

export async function listAgentVersions(
  token: string,
  agentId: string
): Promise<Array<Record<string, unknown>>> {
  return assertNotStub(await api.get(API_ENDPOINTS.RELIABILITY.AGENT_VERSIONS(agentId), { token }));
}

export async function deployAgentVersion(
  token: string,
  agentId: string,
  versionId: string
): Promise<Record<string, unknown>> {
  return assertNotStub(
    await api.post(API_ENDPOINTS.RELIABILITY.AGENT_VERSION_DEPLOY(agentId, versionId), {}, { token })
  );
}

export async function rollbackAgentVersion(
  token: string,
  agentId: string,
  versionId: string
): Promise<Record<string, unknown>> {
  return assertNotStub(
    await api.post(API_ENDPOINTS.RELIABILITY.AGENT_VERSION_ROLLBACK(agentId, versionId), {}, { token })
  );
}

export async function compareAgentVersions(
  token: string,
  agentId: string,
  left: string,
  right: string
): Promise<Record<string, unknown>> {
  return assertNotStub(
    await api.get(
      `${API_ENDPOINTS.RELIABILITY.AGENT_VERSIONS_COMPARE(agentId)}?left=${left}&right=${right}`,
      { token }
    )
  );
}

export async function runOptimizationCycle(token: string): Promise<Record<string, unknown>> {
  return assertNotStub(await api.post(API_ENDPOINTS.RELIABILITY.OPTIMIZATION_CYCLE, {}, { token }));
}

export async function applyRecommendation(
  token: string,
  id: string
): Promise<Record<string, unknown>> {
  return assertNotStub(
    await api.post(API_ENDPOINTS.RELIABILITY.APPLY_RECOMMENDATION(id), {}, { token })
  );
}

export async function rollbackRecommendation(
  token: string,
  id: string
): Promise<Record<string, unknown>> {
  return assertNotStub(
    await api.post(API_ENDPOINTS.RELIABILITY.ROLLBACK_RECOMMENDATION(id), {}, { token })
  );
}

export async function listKnowledgeIntelligence(
  token: string
): Promise<Array<Record<string, unknown>>> {
  return assertNotStub(await api.get(API_ENDPOINTS.RELIABILITY.KNOWLEDGE_INTELLIGENCE, { token }));
}

export async function listIncidents(token: string): Promise<Array<Record<string, unknown>>> {
  return assertNotStub(await api.get(API_ENDPOINTS.RELIABILITY.INCIDENTS, { token }));
}

export async function listExperiments(token: string): Promise<Array<Record<string, unknown>>> {
  return assertNotStub(await api.get(API_ENDPOINTS.RELIABILITY.EXPERIMENTS, { token }));
}

export async function getCostSummary(token: string): Promise<Record<string, unknown>> {
  return assertNotStub(await api.get(API_ENDPOINTS.RELIABILITY.COSTS, { token }));
}

export async function getOperationsIntelligence(token: string): Promise<Record<string, unknown>> {
  return assertNotStub(
    await api.get(API_ENDPOINTS.RELIABILITY.OPERATIONS_INTELLIGENCE, { token })
  );
}
