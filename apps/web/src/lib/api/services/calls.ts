import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";
import { toCall, toPaginated } from "@/lib/api/transform";
import type { Call, PaginatedResponse } from "@/types";

export interface CallListParams {
  agentId?: string;
  direction?: Call["direction"];
  status?: Call["status"];
  page?: number;
  pageSize?: number;
}

export interface CallTranscript {
  callId: string;
  transcript: string;
  segments?: {
    sequence?: number;
    speaker?: string;
    role?: string;
    text?: string;
    is_final?: boolean;
  }[];
}

function buildQuery(params: CallListParams): string {
  const search = new URLSearchParams();
  if (params.agentId) search.set("agent_id", params.agentId);
  if (params.direction) search.set("direction", params.direction);
  if (params.status) search.set("status", params.status);
  if (params.page) search.set("page", String(params.page));
  if (params.pageSize) search.set("page_size", String(params.pageSize));
  const query = search.toString();
  return query ? `?${query}` : "";
}

export async function listCalls(
  token: string,
  params: CallListParams = {}
): Promise<PaginatedResponse<Call>> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    `${API_ENDPOINTS.CALLS.LIST}${buildQuery(params)}`,
    { token }
  );
  return toPaginated(assertNotStub<Record<string, unknown>>(data), toCall);
}

export async function getCall(token: string, id: string): Promise<Call> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.CALLS.GET(id),
    { token }
  );
  return toCall(assertNotStub<Record<string, unknown>>(data));
}

export async function getCallTranscript(token: string, id: string): Promise<CallTranscript> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.CALLS.TRANSCRIPT(id),
    { token }
  );
  const raw = assertNotStub<Record<string, unknown>>(data);
  return {
    callId: String(raw.call_id ?? id),
    transcript: String(raw.transcript ?? ""),
    segments: Array.isArray(raw.segments)
      ? raw.segments.map((s) => {
          const seg = s as Record<string, unknown>;
          return {
            sequence: seg.sequence != null ? Number(seg.sequence) : undefined,
            speaker: seg.speaker ? String(seg.speaker) : undefined,
            role: seg.role ? String(seg.role) : undefined,
            text: seg.text ? String(seg.text) : undefined,
            is_final: seg.is_final != null ? Boolean(seg.is_final) : undefined,
          };
        })
      : undefined,
  };
}

export async function getCallRecording(
  token: string,
  id: string
): Promise<{ url?: string; proxyUrl?: string; message?: string; recordingStatus?: string }> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.CALLS.RECORDING(id),
    { token }
  );
  const raw = assertNotStub<Record<string, unknown>>(data);
  return {
    url: raw.url ? String(raw.url) : undefined,
    proxyUrl: raw.proxy_url ? String(raw.proxy_url) : undefined,
    message: raw.message ? String(raw.message) : undefined,
    recordingStatus: raw.recording_status ? String(raw.recording_status) : undefined,
  };
}

export async function initiateOutboundCall(
  token: string,
  payload: { agentId: string; phoneNumber: string; metadata?: Record<string, unknown> }
): Promise<Call> {
  const data = await api.post<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.CALLS.OUTBOUND,
    {
      agent_id: payload.agentId,
      phone_number: payload.phoneNumber,
      metadata: payload.metadata,
    },
    { token }
  );
  return toCall(assertNotStub<Record<string, unknown>>(data));
}

export interface CallEventItem {
  id: string;
  eventType: string;
  payload?: Record<string, unknown> | null;
  createdAt: string;
}

export async function getCallEvents(token: string, id: string): Promise<CallEventItem[]> {
  const data = await api.get<Array<Record<string, unknown>> | { message: string }>(
    API_ENDPOINTS.CALLS.EVENTS(id),
    { token }
  );
  const rows = assertNotStub<Array<Record<string, unknown>>>(data);
  return rows.map((raw) => ({
    id: String(raw.id),
    eventType: String(raw.event_type ?? raw.eventType ?? ""),
    payload: (raw.payload as Record<string, unknown> | null) ?? null,
    createdAt: String(raw.created_at ?? raw.createdAt ?? ""),
  }));
}
