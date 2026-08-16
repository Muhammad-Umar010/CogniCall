import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";
import type { CallIntelligence } from "@/types";

function toIntelligence(raw: Record<string, unknown>): CallIntelligence {
  return {
    callId: String(raw.call_id ?? ""),
    processingStatus: String(raw.processing_status ?? "pending") as CallIntelligence["processingStatus"],
    processingError: raw.processing_error ? String(raw.processing_error) : undefined,
    summary: raw.summary ? String(raw.summary) : undefined,
    shortSummary: raw.short_summary ? String(raw.short_summary) : undefined,
    outcome: raw.outcome ? String(raw.outcome) : undefined,
    outcomeConfidence: raw.outcome_confidence != null ? Number(raw.outcome_confidence) : undefined,
    outcomeReason: raw.outcome_reason ? String(raw.outcome_reason) : undefined,
    primaryIntent: raw.primary_intent ? String(raw.primary_intent) : undefined,
    intentConfidence: raw.intent_confidence != null ? Number(raw.intent_confidence) : undefined,
    secondaryIntents: Array.isArray(raw.secondary_intents)
      ? raw.secondary_intents.map(String)
      : undefined,
    overallSentiment: raw.overall_sentiment ? String(raw.overall_sentiment) : undefined,
    sentimentScore: raw.sentiment_score != null ? Number(raw.sentiment_score) : undefined,
    sentimentConfidence:
      raw.sentiment_confidence != null ? Number(raw.sentiment_confidence) : undefined,
    sentimentReason: raw.sentiment_reason ? String(raw.sentiment_reason) : undefined,
    topics: Array.isArray(raw.topics)
      ? raw.topics.map((t) => {
          const topic = t as Record<string, unknown>;
          return {
            name: String(topic.name ?? ""),
            confidence: topic.confidence != null ? Number(topic.confidence) : undefined,
            referenceText: topic.reference_text ? String(topic.reference_text) : undefined,
          };
        })
      : [],
    actionItems: Array.isArray(raw.action_items)
      ? raw.action_items.map((a) => {
          const item = a as Record<string, unknown>;
          return {
            id: String(item.id ?? ""),
            description: String(item.description ?? ""),
            priority: item.priority ? String(item.priority) : undefined,
            responsibleParty: item.responsible_party ? String(item.responsible_party) : undefined,
            status: String(item.status ?? "open"),
          };
        })
      : [],
    agentPerformance: raw.agent_performance
      ? {
          durationSeconds:
            (raw.agent_performance as Record<string, unknown>).duration_seconds != null
              ? Number((raw.agent_performance as Record<string, unknown>).duration_seconds)
              : undefined,
          customerTurnCount:
            (raw.agent_performance as Record<string, unknown>).customer_turn_count != null
              ? Number((raw.agent_performance as Record<string, unknown>).customer_turn_count)
              : undefined,
          agentTurnCount:
            (raw.agent_performance as Record<string, unknown>).agent_turn_count != null
              ? Number((raw.agent_performance as Record<string, unknown>).agent_turn_count)
              : undefined,
          toolUsageCount:
            (raw.agent_performance as Record<string, unknown>).tool_usage_count != null
              ? Number((raw.agent_performance as Record<string, unknown>).tool_usage_count)
              : undefined,
          knowledgeSearchCount:
            (raw.agent_performance as Record<string, unknown>).knowledge_search_count != null
              ? Number((raw.agent_performance as Record<string, unknown>).knowledge_search_count)
              : undefined,
          escalationOccurred:
            (raw.agent_performance as Record<string, unknown>).escalation_occurred != null
              ? Boolean((raw.agent_performance as Record<string, unknown>).escalation_occurred)
              : undefined,
          resolutionAchieved:
            (raw.agent_performance as Record<string, unknown>).resolution_achieved != null
              ? Boolean((raw.agent_performance as Record<string, unknown>).resolution_achieved)
              : undefined,
          measured: ((raw.agent_performance as Record<string, unknown>).measured ??
            {}) as Record<string, string | number | boolean | null>,
          evaluated: ((raw.agent_performance as Record<string, unknown>).evaluated ??
            {}) as Record<string, string | null>,
        }
      : undefined,
    quality: raw.quality
      ? {
          qualityScore:
            (raw.quality as Record<string, unknown>).quality_score != null
              ? Number((raw.quality as Record<string, unknown>).quality_score)
              : undefined,
          dimensions: Array.isArray((raw.quality as Record<string, unknown>).dimensions)
            ? ((raw.quality as Record<string, unknown>).dimensions as Record<string, unknown>[]).map(
                (d) => ({
                  name: String(d.name ?? ""),
                  score: d.score != null ? Number(d.score) : undefined,
                  notes: d.notes ? String(d.notes) : undefined,
                })
              )
            : [],
          modelProvider: (raw.quality as Record<string, unknown>).model_provider
            ? String((raw.quality as Record<string, unknown>).model_provider)
            : undefined,
          modelName: (raw.quality as Record<string, unknown>).model_name
            ? String((raw.quality as Record<string, unknown>).model_name)
            : undefined,
          promptVersion: (raw.quality as Record<string, unknown>).prompt_version
            ? String((raw.quality as Record<string, unknown>).prompt_version)
            : undefined,
          generatedAt: (raw.quality as Record<string, unknown>).generated_at
            ? String((raw.quality as Record<string, unknown>).generated_at)
            : undefined,
        }
      : undefined,
    handoff: raw.handoff
      ? {
          requestedHuman:
            (raw.handoff as Record<string, unknown>).requested_human != null
              ? Boolean((raw.handoff as Record<string, unknown>).requested_human)
              : undefined,
          handoffOccurred: Boolean((raw.handoff as Record<string, unknown>).handoff_occurred),
          factualHandoffStatus: (raw.handoff as Record<string, unknown>).factual_handoff_status
            ? String((raw.handoff as Record<string, unknown>).factual_handoff_status)
            : undefined,
          escalationIndicators: Array.isArray(
            (raw.handoff as Record<string, unknown>).escalation_indicators
          )
            ? ((raw.handoff as Record<string, unknown>).escalation_indicators as unknown[]).map(
                String
              )
            : [],
          source: String((raw.handoff as Record<string, unknown>).source ?? "both"),
        }
      : undefined,
    ragAnalysis: (raw.rag_analysis as Record<string, unknown> | null) ?? undefined,
    modelProvider: raw.model_provider ? String(raw.model_provider) : undefined,
    modelName: raw.model_name ? String(raw.model_name) : undefined,
    promptVersion: raw.prompt_version ? String(raw.prompt_version) : undefined,
    processingVersion: raw.processing_version ? String(raw.processing_version) : undefined,
    generatedAt: raw.generated_at ? String(raw.generated_at) : undefined,
    configurationRequired: Array.isArray(raw.configuration_required)
      ? raw.configuration_required.map(String)
      : undefined,
  };
}

export async function getCallIntelligence(token: string, id: string): Promise<CallIntelligence> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.CALLS.INTELLIGENCE(id),
    { token }
  );
  return toIntelligence(assertNotStub<Record<string, unknown>>(data));
}

export async function reprocessCallIntelligence(
  token: string,
  id: string
): Promise<{ message: string; callId: string }> {
  const data = await api.post<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.CALLS.REPROCESS(id),
    undefined,
    { token }
  );
  const raw = assertNotStub<Record<string, unknown>>(data);
  return {
    message: String(raw.message ?? "scheduled"),
    callId: String(raw.call_id ?? id),
  };
}

export async function downloadCallRecording(token: string, id: string): Promise<Blob> {
  const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  const response = await fetch(`${API_URL}/api/v1${API_ENDPOINTS.CALLS.RECORDING_DOWNLOAD(id)}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) {
    throw new Error(`Recording download failed (${response.status})`);
  }
  return response.blob();
}
