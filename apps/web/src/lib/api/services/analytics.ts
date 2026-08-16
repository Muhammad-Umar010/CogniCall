import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";

export interface AnalyticsOverview {
  totalCalls: number;
  activeAgents: number;
  avgCallDurationSeconds: number;
  successRate: number;
  completedCalls: number;
  failedCalls: number;
  resolutionRate: number | null;
  escalationRate: number | null;
  avgQualityScore: number | null;
  intelligenceProcessedCount: number;
}

export interface CallAnalytics {
  period: string;
  totalCalls: number;
  inboundCalls: number;
  outboundCalls: number;
  avgDurationSeconds: number;
  dataPoints: Record<string, unknown>[];
}

export interface AgentAnalytics {
  agentId: string;
  agentName: string;
  totalCalls: number;
  avgDurationSeconds: number;
  successRate: number;
  resolutionRate: number | null;
  escalationRate: number | null;
  avgQualityScore: number | null;
  topIntent: string | null;
}

export async function getAnalyticsOverview(token: string): Promise<AnalyticsOverview> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.ANALYTICS.OVERVIEW,
    { token }
  );
  const raw = assertNotStub<Record<string, unknown>>(data);
  return {
    totalCalls: Number(raw.total_calls ?? 0),
    activeAgents: Number(raw.active_agents ?? 0),
    avgCallDurationSeconds: Number(raw.avg_call_duration_seconds ?? 0),
    successRate: Number(raw.success_rate ?? 0),
    completedCalls: Number(raw.completed_calls ?? 0),
    failedCalls: Number(raw.failed_calls ?? 0),
    resolutionRate: raw.resolution_rate != null ? Number(raw.resolution_rate) : null,
    escalationRate: raw.escalation_rate != null ? Number(raw.escalation_rate) : null,
    avgQualityScore: raw.avg_quality_score != null ? Number(raw.avg_quality_score) : null,
    intelligenceProcessedCount: Number(raw.intelligence_processed_count ?? 0),
  };
}

export async function getCallAnalytics(token: string): Promise<CallAnalytics> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.ANALYTICS.CALLS,
    { token }
  );
  const raw = assertNotStub<Record<string, unknown>>(data);
  return {
    period: String(raw.period ?? ""),
    totalCalls: Number(raw.total_calls ?? 0),
    inboundCalls: Number(raw.inbound_calls ?? 0),
    outboundCalls: Number(raw.outbound_calls ?? 0),
    avgDurationSeconds: Number(raw.avg_duration_seconds ?? 0),
    dataPoints: Array.isArray(raw.data_points) ? (raw.data_points as Record<string, unknown>[]) : [],
  };
}

export async function getAgentAnalytics(token: string): Promise<AgentAnalytics[]> {
  const data = await api.get<unknown[] | { message: string }>(API_ENDPOINTS.ANALYTICS.AGENTS, {
    token,
  });
  const items = assertNotStub<unknown[]>(data);
  return items.map((item) => {
    const raw = item as Record<string, unknown>;
    return {
      agentId: String(raw.agent_id ?? ""),
      agentName: String(raw.agent_name ?? ""),
      totalCalls: Number(raw.total_calls ?? 0),
      avgDurationSeconds: Number(raw.avg_duration_seconds ?? 0),
      successRate: Number(raw.success_rate ?? 0),
      resolutionRate: raw.resolution_rate != null ? Number(raw.resolution_rate) : null,
      escalationRate: raw.escalation_rate != null ? Number(raw.escalation_rate) : null,
      avgQualityScore: raw.avg_quality_score != null ? Number(raw.avg_quality_score) : null,
      topIntent: raw.top_intent ? String(raw.top_intent) : null,
    };
  });
}

export async function exportAnalytics(token: string, format = "csv"): Promise<{ message: string }> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    `${API_ENDPOINTS.ANALYTICS.EXPORT}?format=${format}`,
    { token }
  );
  return assertNotStub<Record<string, unknown>>(data) as { message: string };
}

export async function getIntelligenceAnalytics(
  token: string,
  period = "30d"
): Promise<import("@/types").IntelligenceAnalytics> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    `${API_ENDPOINTS.ANALYTICS.INTELLIGENCE}?period=${period}`,
    { token }
  );
  const raw = assertNotStub<Record<string, unknown>>(data);
  return {
    resolutionRate: Number(raw.resolution_rate ?? 0),
    escalationRate: Number(raw.escalation_rate ?? 0),
    avgQualityScore: raw.avg_quality_score != null ? Number(raw.avg_quality_score) : null,
    sentimentDistribution: (raw.sentiment_distribution as Record<string, number>) ?? {},
    topIntents: Array.isArray(raw.top_intents)
      ? raw.top_intents.map((item) => {
          const row = item as Record<string, unknown>;
          return { intent: String(row.intent ?? ""), count: Number(row.count ?? 0) };
        })
      : [],
    topTopics: Array.isArray(raw.top_topics)
      ? raw.top_topics.map((item) => {
          const row = item as Record<string, unknown>;
          return { topic: String(row.topic ?? ""), count: Number(row.count ?? 0) };
        })
      : [],
    completedIntelligenceCount: Number(raw.completed_intelligence_count ?? 0),
  };
}
