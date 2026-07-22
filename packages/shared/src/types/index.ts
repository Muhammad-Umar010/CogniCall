export type AgentStatus = "draft" | "active" | "paused" | "archived";
export type CallDirection = "inbound" | "outbound";
export type CallStatus = "initiated" | "ringing" | "in_progress" | "completed" | "failed";
export type UserRole = "owner" | "admin" | "member";
export type TenantPlan = "free" | "starter" | "professional" | "enterprise";
export type PaymentProvider = "paddle" | "lemon_squeezy" | "paypal" | "stripe";
export type SubscriptionStatus = "active" | "cancelled" | "past_due" | "trialing" | "paused";

export interface ApiResponse<T> {
  data: T;
  message?: string;
}

export interface ApiErrorResponse {
  code: string;
  message: string;
}
