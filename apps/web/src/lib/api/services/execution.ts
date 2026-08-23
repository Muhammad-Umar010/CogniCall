import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";

export interface ExecutionStatistics {
  counts: {
    active: number;
    waiting: number;
    retrying: number;
    completed: number;
    failed: number;
    cancelled: number;
    total: number;
  };
  autonomous_resolution_rate: number;
  autonomous_execution_rate: number;
  action_success_rate: number;
  recovery_rate: number;
  human_dependency_rate: number;
  average_duration_seconds: number;
  average_steps: number;
  average_retries: number;
  common_failures: Array<{ reason: string; count: number }>;
}

export interface ExecutionWorkflow {
  id: string;
  customer_request: string;
  workflow_type: string;
  status: string;
  channel: string;
  current_step: number;
  outcome: string | null;
  error_information: string | null;
  human_intervened: boolean;
  recovered: boolean;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  call_id: string | null;
  contact_id: string | null;
  steps?: Array<{
    id: string;
    sequence: number;
    step_type: string;
    tool_id: string | null;
    status: string;
    verification_status: string | null;
    retry_count: number;
    error_information: string | null;
    started_at: string | null;
    completed_at: string | null;
  }>;
}

export async function getExecutionStatistics(token: string): Promise<ExecutionStatistics> {
  return assertNotStub(await api.get(API_ENDPOINTS.EXECUTION.STATISTICS, { token }));
}

export async function listExecutionWorkflows(
  token: string,
  status?: string,
): Promise<{ items: ExecutionWorkflow[]; total: number }> {
  const suffix = status ? `?status=${encodeURIComponent(status)}` : "";
  return assertNotStub(await api.get(`${API_ENDPOINTS.EXECUTION.WORKFLOWS}${suffix}`, { token }));
}

export async function getExecutionWorkflow(token: string, id: string): Promise<ExecutionWorkflow> {
  return assertNotStub(await api.get(API_ENDPOINTS.EXECUTION.GET(id), { token }));
}
