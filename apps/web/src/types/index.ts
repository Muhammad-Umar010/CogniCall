export interface User {
  id: string;
  email: string;
  fullName: string;
  role: "owner" | "admin" | "member";
  tenantId: string;
}

export interface Tenant {
  id: string;
  name: string;
  slug: string;
  plan: "free" | "starter" | "professional" | "enterprise";
}

export interface Agent {
  id: string;
  name: string;
  description?: string;
  voiceId?: string;
  status: "draft" | "active" | "paused" | "archived";
  isActive: boolean;
  createdAt: string;
  updatedAt: string;
}

export interface Call {
  id: string;
  agentId: string;
  direction: "inbound" | "outbound";
  status: "initiated" | "ringing" | "in_progress" | "completed" | "failed";
  phoneNumber?: string;
  durationSeconds?: number;
  createdAt: string;
}

export interface SubscriptionPlan {
  id: string;
  name: string;
  price: number;
  currency: string;
  interval: "month" | "year";
  features: string[];
}

export interface ApiError {
  code: string;
  message: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
  pages: number;
}
