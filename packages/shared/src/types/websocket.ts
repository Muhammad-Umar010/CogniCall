export type WebSocketEventType =
  | "call.started"
  | "call.updated"
  | "call.completed"
  | "call.failed"
  | "handoff.requested"
  | "handoff.accepted"
  | "agent.deployed"
  | "dashboard.metrics";

export interface WebSocketMessage<T = unknown> {
  event_type: WebSocketEventType;
  tenant_id: string;
  payload: T;
  timestamp: string;
}

export interface CallEventPayload {
  call_id: string;
  agent_id: string;
  status: string;
  direction: string;
  phone_number?: string;
}

export interface DashboardMetricsPayload {
  active_calls: number;
  queued_handoffs: number;
  agents_online: number;
  calls_today: number;
}
