import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";

export interface CustomerSummary {
  id: string;
  phone_number: string;
  email: string | null;
  display_name: string | null;
  lifecycle_state: string;
  created_at?: string;
}

export interface CustomerStatistics {
  customers: number;
  lifecycle_counts: Record<string, number>;
  journey_counts: Record<string, number>;
  followup_counts: Record<string, number>;
  blocked_communications: number;
  opted_out_customers: number;
  journey_completion_rate: number;
  followup_success_rate: number;
  unresolved_customer_rate: number;
  lifecycle_conversion_rate: number;
  active_journeys: Array<{
    id: string;
    customer_id: string;
    journey_type: string;
    current_objective: string | null;
    current_step: number;
    next_action: string | null;
    status: string;
    error_information: string | null;
    scheduled_at: string | null;
  }>;
  upcoming_followups: Array<{
    id: string;
    customer_id: string;
    objective: string;
    channel: string;
    status: string;
    scheduled_at: string;
    block_reason: string | null;
  }>;
}

export interface CustomerContext {
  customer: CustomerSummary;
  lifecycle: { state: string; source: string; confidence: number | null; reason: string | null };
  preferences: {
    preferred_channel: string | null;
    opted_out: boolean;
    do_not_contact: boolean;
    sms_enabled: boolean;
    email_enabled: boolean;
    voice_enabled: boolean;
    quiet_hours_start: string | null;
    quiet_hours_end: string | null;
    frequency_limit_per_day: number;
  };
  memories: Array<{
    id: string;
    key: string;
    value: string;
    source_kind: string;
    is_verified: boolean;
  }>;
  journeys: Array<{
    id: string;
    journey_type: string;
    current_objective: string | null;
    current_step: number;
    next_action: string | null;
    status: string;
    scheduled_at: string | null;
    error_information: string | null;
    steps?: Array<{
      sequence: number;
      step_type: string;
      tool_id: string | null;
      status: string;
      error_information: string | null;
    }>;
  }>;
  followups: Array<{
    id: string;
    objective: string;
    channel: string;
    status: string;
    scheduled_at: string;
    block_reason: string | null;
  }>;
  calls: Array<{
    id: string;
    status: string;
    direction: string | null;
    created_at: string | null;
    disposition?: string | null;
  }>;
  contacts?: Array<{
    id: string;
    campaign_id: string;
    name: string | null;
    status: string | null;
    last_outcome: string | null;
  }>;
  workflows?: Array<{
    id: string;
    status: string;
    workflow_type: string;
    customer_request: string | null;
    outcome: string | null;
  }>;
  intelligence?: Array<{
    call_id: string;
    primary_intent: string | null;
    overall_sentiment: string | null;
    outcome: string | null;
  }>;
  timeline: Array<{
    id: string;
    event_type: string;
    channel: string | null;
    outcome: string | null;
    source: string | null;
    created_at: string;
  }>;
  unresolved_objectives: string[];
  next_action?: { action: string; when: string; reason: string };
}

export async function listCustomers(
  token: string,
): Promise<{ items: CustomerSummary[]; total: number; page: number; page_size: number }> {
  return assertNotStub(await api.get(API_ENDPOINTS.CUSTOMERS.LIST, { token }));
}

export async function getCustomerContext(token: string, id: string): Promise<CustomerContext> {
  return assertNotStub(await api.get(API_ENDPOINTS.CUSTOMERS.GET(id), { token }));
}

export async function getCustomerStatistics(token: string): Promise<CustomerStatistics> {
  return assertNotStub(await api.get(API_ENDPOINTS.CUSTOMERS.STATISTICS, { token }));
}

export async function getJourney(
  token: string,
  id: string,
): Promise<CustomerContext["journeys"][number] & { steps?: Array<{ sequence: number; step_type: string; tool_id: string | null; status: string; error_information: string | null }> }> {
  return assertNotStub(await api.get(API_ENDPOINTS.CUSTOMERS.JOURNEY(id), { token }));
}
