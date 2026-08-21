export const APP_NAME = "CogniCall";
export const API_VERSION = "v1";

export * from "./api-endpoints";

export const AGENT_STATUSES = ["draft", "active", "paused", "archived"] as const;
export const CALL_DIRECTIONS = ["inbound", "outbound"] as const;
export const USER_ROLES = ["owner", "admin", "member"] as const;
export const TENANT_PLANS = [
  "free_trial",
  "standard",
  "pro",
  "pro_plus",
  "ultimate",
] as const;
export const PAYMENT_PROVIDERS = ["paddle", "lemon_squeezy", "paypal", "stripe"] as const;

export const DEFAULT_PAGE_SIZE = 20;
export const MAX_PAGE_SIZE = 100;
