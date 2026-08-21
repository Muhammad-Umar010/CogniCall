import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";

export interface PracticeSession {
  id: string;
  agentId: string;
  campaignId?: string;
  status: string;
  conversationId?: string;
  transcript: Array<{ role: string; content: string }>;
  createdAt: string;
}

export interface PracticeEvaluation {
  id: string;
  status: string;
  overallScore: number | null;
  dimensions: Record<string, number> | null;
  summary?: string;
  errorMessage?: string;
}

function toSession(raw: Record<string, unknown>): PracticeSession {
  return {
    id: String(raw.id),
    agentId: String(raw.agent_id),
    campaignId: raw.campaign_id ? String(raw.campaign_id) : undefined,
    status: String(raw.status),
    conversationId: raw.conversation_id ? String(raw.conversation_id) : undefined,
    transcript: Array.isArray(raw.transcript)
      ? (raw.transcript as Array<{ role: string; content: string }>)
      : [],
    createdAt: String(raw.created_at ?? ""),
  };
}

export async function listPracticeSessions(token: string): Promise<PracticeSession[]> {
  const data = assertNotStub<Array<Record<string, unknown>>>(
    await api.get(API_ENDPOINTS.PRACTICE.SESSIONS, { token })
  );
  return data.map(toSession);
}

export async function createPracticeSession(
  token: string,
  agentId: string,
  campaignId?: string
): Promise<PracticeSession> {
  const data = assertNotStub<Record<string, unknown>>(
    await api.post(
      API_ENDPOINTS.PRACTICE.SESSIONS,
      { agent_id: agentId, campaign_id: campaignId },
      { token }
    )
  );
  return toSession(data);
}

export async function runPracticeTurn(
  token: string,
  sessionId: string,
  message: string
): Promise<{ content: string; session: PracticeSession; configurationRequired?: string[] }> {
  const data = assertNotStub<Record<string, unknown>>(
    await api.post(API_ENDPOINTS.PRACTICE.TURNS(sessionId), { message }, { token })
  );
  return {
    content: String(data.content ?? ""),
    session: toSession((data.session as Record<string, unknown>) ?? {}),
    configurationRequired: Array.isArray(data.configuration_required)
      ? (data.configuration_required as string[])
      : undefined,
  };
}

export async function evaluatePractice(
  token: string,
  sessionId: string
): Promise<PracticeEvaluation> {
  const raw = assertNotStub<Record<string, unknown>>(
    await api.post(API_ENDPOINTS.PRACTICE.EVALUATE(sessionId), undefined, { token })
  );
  return {
    id: String(raw.id),
    status: String(raw.status),
    overallScore: raw.overall_score == null ? null : Number(raw.overall_score),
    dimensions: (raw.dimensions as Record<string, number> | null) ?? null,
    summary: raw.summary ? String(raw.summary) : undefined,
    errorMessage: raw.error_message ? String(raw.error_message) : undefined,
  };
}
