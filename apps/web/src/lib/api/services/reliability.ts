import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";

export interface ComponentHealth {
  name: string;
  status: string;
  detail?: string | null;
}

export interface OperationsOverview {
  generatedAt: string;
  system: ComponentHealth[];
  voice: Record<string, unknown>;
  campaigns: Record<string, unknown>;
  reliability: Record<string, unknown>;
  ai: Record<string, unknown>;
  workforce?: Record<string, unknown> | null;
  quality?: Record<string, unknown> | null;
  problems?: Record<string, unknown> | null;
  optimization?: Record<string, unknown> | null;
  cost?: Record<string, unknown> | null;
  metrics?: Record<string, unknown> | null;
}

export interface CircuitBreaker {
  dependency: string;
  state: string;
  failureCount: number;
  lastError?: string | null;
}

export interface ProviderHealth {
  provider: string;
  category: string;
  status: string;
  failureCount: number;
  configured: boolean;
  lastError?: string | null;
}

export interface OptimizationRecommendation {
  id: string;
  campaignId?: string;
  agentId?: string;
  category: string;
  recommendation: string;
  evidence?: Record<string, unknown>;
  proposedChange?: Record<string, unknown>;
  expectedImpact?: string;
  confidence: number;
  status: string;
  autoApplied: boolean;
  safetyClass?: string;
  currentConfiguration?: Record<string, unknown>;
  rejectedReason?: string;
}

export interface KnowledgeGap {
  id: string;
  query: string;
  reason: string;
  occurrenceCount: number;
}

export interface AgentScore {
  agentId: string;
  score: number;
  label: string;
  csatClaimed: boolean;
  weights: Record<string, number>;
  components: Record<string, number>;
  metrics: Record<string, unknown>;
}

export async function getOperationsOverview(token: string): Promise<OperationsOverview> {
  const raw = assertNotStub<Record<string, unknown>>(
    await api.get(API_ENDPOINTS.RELIABILITY.OPERATIONS, { token })
  );
  return {
    generatedAt: String(raw.generated_at ?? ""),
    system: Array.isArray(raw.system)
      ? (raw.system as Record<string, unknown>[]).map((item) => ({
          name: String(item.name ?? ""),
          status: String(item.status ?? "unknown"),
          detail: item.detail ? String(item.detail) : null,
        }))
      : [],
    voice: (raw.voice as Record<string, unknown>) || {},
    campaigns: (raw.campaigns as Record<string, unknown>) || {},
    reliability: (raw.reliability as Record<string, unknown>) || {},
    ai: (raw.ai as Record<string, unknown>) || {},
    workforce: (raw.workforce as Record<string, unknown>) || null,
    quality: (raw.quality as Record<string, unknown>) || null,
    problems: (raw.problems as Record<string, unknown>) || null,
    optimization: (raw.optimization as Record<string, unknown>) || null,
    cost: (raw.cost as Record<string, unknown>) || null,
    metrics: (raw.metrics as Record<string, unknown>) || null,
  };
}

export async function listCircuits(token: string): Promise<CircuitBreaker[]> {
  const data = assertNotStub<Array<Record<string, unknown>>>(
    await api.get(API_ENDPOINTS.RELIABILITY.CIRCUITS, { token })
  );
  return data.map((row) => ({
    dependency: String(row.dependency ?? ""),
    state: String(row.state ?? "unknown"),
    failureCount: Number(row.failure_count ?? 0),
    lastError: row.last_error ? String(row.last_error) : null,
  }));
}

export async function listProviderHealth(token: string): Promise<ProviderHealth[]> {
  const data = assertNotStub<Array<Record<string, unknown>>>(
    await api.get(API_ENDPOINTS.RELIABILITY.PROVIDERS, { token })
  );
  return data.map((row) => ({
    provider: String(row.provider ?? ""),
    category: String(row.category ?? ""),
    status: String(row.status ?? "unknown"),
    failureCount: Number(row.failure_count ?? 0),
    configured: Boolean(row.configured),
    lastError: row.last_error ? String(row.last_error) : null,
  }));
}

export async function listRecommendations(token: string): Promise<OptimizationRecommendation[]> {
  const data = assertNotStub<Array<Record<string, unknown>>>(
    await api.get(API_ENDPOINTS.RELIABILITY.RECOMMENDATIONS, { token })
  );
  return data.map((row) => ({
    id: String(row.id),
    campaignId: row.campaign_id ? String(row.campaign_id) : undefined,
    agentId: row.agent_id ? String(row.agent_id) : undefined,
    category: String(row.category ?? ""),
    recommendation: String(row.recommendation ?? ""),
    evidence: (row.evidence as Record<string, unknown>) || undefined,
    proposedChange: (row.proposed_change as Record<string, unknown>) || undefined,
    expectedImpact: row.expected_impact ? String(row.expected_impact) : undefined,
    confidence: Number(row.confidence ?? 0),
    status: String(row.status ?? "pending"),
    autoApplied: Boolean(row.auto_applied),
    safetyClass: row.safety_class ? String(row.safety_class) : undefined,
    currentConfiguration: (row.current_configuration as Record<string, unknown>) || undefined,
    rejectedReason: row.rejected_reason ? String(row.rejected_reason) : undefined,
  }));
}

export async function generateRecommendations(token: string): Promise<OptimizationRecommendation[]> {
  const data = assertNotStub<Array<Record<string, unknown>>>(
    await api.post(API_ENDPOINTS.RELIABILITY.GENERATE_RECOMMENDATIONS, undefined, { token })
  );
  return data.map((row) => ({
    id: String(row.id),
    category: String(row.category ?? ""),
    recommendation: String(row.recommendation ?? ""),
    confidence: Number(row.confidence ?? 0),
    status: String(row.status ?? "pending"),
    autoApplied: Boolean(row.auto_applied),
  }));
}

export async function listKnowledgeGaps(token: string): Promise<KnowledgeGap[]> {
  const data = assertNotStub<Array<Record<string, unknown>>>(
    await api.get(API_ENDPOINTS.RELIABILITY.KNOWLEDGE_GAPS, { token })
  );
  return data.map((row) => ({
    id: String(row.id),
    query: String(row.query ?? ""),
    reason: String(row.reason ?? ""),
    occurrenceCount: Number(row.occurrence_count ?? 0),
  }));
}

export async function getAgentScore(token: string, agentId: string): Promise<AgentScore> {
  const raw = assertNotStub<Record<string, unknown>>(
    await api.get(API_ENDPOINTS.RELIABILITY.AGENT_SCORE(agentId), { token })
  );
  return {
    agentId: String(raw.agent_id ?? agentId),
    score: Number(raw.score ?? 0),
    label: String(raw.label ?? "operational_performance"),
    csatClaimed: Boolean(raw.csat_claimed),
    weights: (raw.weights as Record<string, number>) || {},
    components: (raw.components as Record<string, number>) || {},
    metrics: (raw.metrics as Record<string, unknown>) || {},
  };
}

export async function getCampaignReliabilityPerformance(
  token: string,
  campaignId: string
): Promise<Record<string, unknown>> {
  return assertNotStub(
    await api.get(API_ENDPOINTS.RELIABILITY.CAMPAIGN_PERFORMANCE(campaignId), { token })
  );
}
