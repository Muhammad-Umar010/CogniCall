import type {
  Agent,
  Call,
  PaginatedResponse,
  SubscriptionPlan,
  Tenant,
  User,
} from "@/types";

export function toUser(raw: Record<string, unknown>): User {
  return {
    id: String(raw.id),
    email: String(raw.email),
    fullName: String(raw.full_name ?? raw.fullName ?? ""),
    role: (raw.role as User["role"]) ?? "member",
    tenantId: String(raw.tenant_id ?? raw.tenantId ?? ""),
  };
}

export function toTenant(raw: Record<string, unknown>): Tenant {
  return {
    id: String(raw.id),
    name: String(raw.name),
    slug: String(raw.slug),
    plan: (raw.plan as Tenant["plan"]) ?? "free",
  };
}

export function toAgent(raw: Record<string, unknown>): Agent {
  return {
    id: String(raw.id),
    name: String(raw.name),
    description: raw.description ? String(raw.description) : undefined,
    voiceId: raw.voice_id ? String(raw.voice_id) : undefined,
    phoneNumber: raw.phone_number ? String(raw.phone_number) : undefined,
    status: (raw.status as Agent["status"]) ?? "draft",
    isActive: Boolean(raw.is_active ?? raw.isActive ?? false),
    createdAt: String(raw.created_at ?? raw.createdAt ?? ""),
    updatedAt: String(raw.updated_at ?? raw.updatedAt ?? ""),
  };
}

export function toCall(raw: Record<string, unknown>): Call {
  return {
    id: String(raw.id),
    agentId: String(raw.agent_id ?? raw.agentId ?? ""),
    direction: (raw.direction as Call["direction"]) ?? "inbound",
    status: (raw.status as Call["status"]) ?? "initiated",
    phoneNumber: raw.phone_number ? String(raw.phone_number) : undefined,
    fromNumber: raw.from_number ? String(raw.from_number) : undefined,
    toNumber: raw.to_number ? String(raw.to_number) : undefined,
    provider: raw.provider ? String(raw.provider) : undefined,
    providerCallId: raw.provider_call_id ? String(raw.provider_call_id) : undefined,
    failureReason: raw.failure_reason ? String(raw.failure_reason) : undefined,
    durationSeconds:
      raw.duration_seconds != null ? Number(raw.duration_seconds) : undefined,
    recordingUrl: raw.recording_url ? String(raw.recording_url) : undefined,
    recordingStatus: raw.recording_status ? String(raw.recording_status) : undefined,
    recordingSid: raw.recording_sid ? String(raw.recording_sid) : undefined,
    conversationId: raw.conversation_id ? String(raw.conversation_id) : undefined,
    startedAt: raw.started_at ? String(raw.started_at) : undefined,
    endedAt: raw.ended_at ? String(raw.ended_at) : undefined,
    queuedAt: raw.queued_at ? String(raw.queued_at) : undefined,
    createdAt: String(raw.created_at ?? raw.createdAt ?? ""),
  };
}

export function toSubscriptionPlan(raw: Record<string, unknown>): SubscriptionPlan {
  return {
    id: String(raw.id),
    name: String(raw.name),
    price: Number(raw.price),
    currency: String(raw.currency),
    interval: (raw.interval as SubscriptionPlan["interval"]) ?? "month",
    features: Array.isArray(raw.features) ? raw.features.map(String) : [],
  };
}

export function toPaginated<T>(
  raw: Record<string, unknown>,
  mapItem: (item: Record<string, unknown>) => T
): PaginatedResponse<T> {
  const items = Array.isArray(raw.items)
    ? raw.items.map((item) => mapItem(item as Record<string, unknown>))
    : [];
  return {
    items,
    total: Number(raw.total ?? items.length),
    page: Number(raw.page ?? 1),
    pageSize: Number(raw.page_size ?? raw.pageSize ?? 20),
    pages: Number(raw.pages ?? 1),
  };
}

export function toSnakePayload(payload: object): Record<string, unknown> {
  const result: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(payload as Record<string, unknown>)) {
    if (value === undefined) continue;
    const snakeKey = key.replace(/[A-Z]/g, (letter) => `_${letter.toLowerCase()}`);
    result[snakeKey] = value;
  }
  return result;
}
