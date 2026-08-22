import type {
  Agent,
  Call,
  CallCrm,
  CrmIntegration,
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
    language: raw.language ? String(raw.language) : undefined,
    greeting: raw.greeting ? String(raw.greeting) : undefined,
    personality: raw.personality ? String(raw.personality) : undefined,
    conversationStyle: raw.conversation_style ? String(raw.conversation_style) : undefined,
    operatingConfig:
      raw.operating_config && typeof raw.operating_config === "object"
        ? (raw.operating_config as Record<string, unknown>)
        : undefined,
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
    disposition: raw.disposition ? String(raw.disposition) : undefined,
    conversationState: raw.conversation_state ? String(raw.conversation_state) : undefined,
    answeredBy: raw.answered_by ? String(raw.answered_by) : undefined,
  };
}

export function toSubscriptionPlan(raw: Record<string, unknown>): SubscriptionPlan {
  const priceCents = Number(raw.price_cents ?? 0);
  return {
    id: String(raw.id),
    name: String(raw.name),
    priceCents,
    displayPrice: String(raw.display_price ?? ""),
    currency: String(raw.currency ?? "USD"),
    interval: String(raw.interval ?? "month"),
    intervalCount: Number(raw.interval_count ?? 1),
    intervalLabel: String(raw.interval_label ?? ""),
    features: Array.isArray(raw.features) ? raw.features.map(String) : [],
    isTrial: Boolean(raw.is_trial),
    usageUnlimited: raw.usage_unlimited !== false,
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

export function toCrmIntegration(raw: Record<string, unknown>): CrmIntegration {
  return {
    id: raw.id ? String(raw.id) : undefined,
    provider: String(raw.provider ?? ""),
    name: String(raw.name ?? raw.provider ?? ""),
    status: String(raw.status ?? "disconnected"),
    isConnected: Boolean(raw.is_connected ?? raw.isConnected),
    configurationRequired: Boolean(raw.configuration_required ?? raw.configurationRequired),
    providerAccountId: raw.provider_account_id
      ? String(raw.provider_account_id)
      : raw.providerAccountId
        ? String(raw.providerAccountId)
        : undefined,
    connectedAt: raw.connected_at
      ? String(raw.connected_at)
      : raw.connectedAt
        ? String(raw.connectedAt)
        : undefined,
    createContactIfMissing: raw.create_contact_if_missing !== false,
  };
}

export function toCallCrm(raw: Record<string, unknown>): CallCrm {
  const jobs = Array.isArray(raw.jobs) ? raw.jobs : [];
  return {
    callId: String(raw.call_id ?? raw.callId ?? ""),
    connectedProviders: Array.isArray(raw.connected_providers)
      ? raw.connected_providers.map(String)
      : Array.isArray(raw.connectedProviders)
        ? raw.connectedProviders.map(String)
        : [],
    jobs: jobs.map((item) => {
      const job = item as Record<string, unknown>;
      const contact = (job.contact as Record<string, unknown> | null) ?? null;
      return {
        id: job.id ? String(job.id) : undefined,
        provider: String(job.provider ?? ""),
        status: String(job.status ?? "pending"),
        attempts: Number(job.attempts ?? 0),
        errorMessage: job.error_message
          ? String(job.error_message)
          : job.errorMessage
            ? String(job.errorMessage)
            : undefined,
        providerObjectId: job.provider_object_id
          ? String(job.provider_object_id)
          : job.providerObjectId
            ? String(job.providerObjectId)
            : undefined,
        startedAt: job.started_at
          ? String(job.started_at)
          : job.startedAt
            ? String(job.startedAt)
            : undefined,
        completedAt: job.completed_at
          ? String(job.completed_at)
          : job.completedAt
            ? String(job.completedAt)
            : undefined,
        contact: contact
          ? {
              phoneNumber: contact.phone_number
                ? String(contact.phone_number)
                : contact.phoneNumber
                  ? String(contact.phoneNumber)
                  : undefined,
              externalContactId: contact.external_contact_id
                ? String(contact.external_contact_id)
                : contact.externalContactId
                  ? String(contact.externalContactId)
                  : undefined,
              externalContactType: contact.external_contact_type
                ? String(contact.external_contact_type)
                : contact.externalContactType
                  ? String(contact.externalContactType)
                  : undefined,
              displayName: contact.display_name
                ? String(contact.display_name)
                : contact.displayName
                  ? String(contact.displayName)
                  : undefined,
              source: contact.source ? String(contact.source) : undefined,
            }
          : undefined,
      };
    }),
  };
}
