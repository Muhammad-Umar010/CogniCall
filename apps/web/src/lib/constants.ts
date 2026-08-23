export const APP_NAME = "CogniCall";
export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";
export const AI_WS_URL = process.env.NEXT_PUBLIC_AI_WS_URL || "ws://localhost:8001";
export const ROUTES = {
  HOME: "/",
  LOGIN: "/login",
  REGISTER: "/register",
  FORGOT_PASSWORD: "/forgot-password",
  RESET_PASSWORD: "/reset-password",
  DASHBOARD: "/dashboard",
  AGENTS: "/agents",
  AGENT_NEW: "/agents/new",
  AGENT_DETAIL: (id: string) => `/agents/${id}`,
  AGENT_PERFORMANCE: (id: string) => `/agents/${id}/performance`,
  CALLS: "/calls",
  CALL_DETAIL: (id: string) => `/calls/${id}`,
  ANALYTICS: "/analytics",
  BILLING: "/billing",
  INTEGRATIONS: "/integrations",
  KNOWLEDGE: "/knowledge",
  VOICE: "/voice",
  CAMPAIGNS: "/campaigns",
  CAMPAIGN_NEW: "/campaigns/new",
  CAMPAIGN_DETAIL: (id: string) => `/campaigns/${id}`,
  CAMPAIGN_PERFORMANCE: (id: string) => `/campaigns/${id}/performance`,
  PRACTICE: "/practice",
  WORKFORCE: "/workforce",
  WORKFORCE_NETWORK: "/workforce/network",
  WORKFORCE_DETAIL: (id: string) => `/workforce/${id}`,
  MONITORING: "/monitoring",
  OPERATIONS: "/operations",
  OPERATIONS_WORKFLOWS: "/operations/workflows",
  OPERATIONS_WORKFLOW_DETAIL: (id: string) => `/operations/workflows/${id}`,
  CUSTOMERS: "/customers",
  CUSTOMER_DETAIL: (id: string) => `/customers/${id}`,
  OPTIMIZATION: "/optimization",
  KNOWLEDGE_INTELLIGENCE: "/knowledge/intelligence",
  ANALYTICS_COSTS: "/analytics/costs",
  AGENT_VERSIONS: (id: string) => `/agents/${id}/versions`,
  SETTINGS: "/settings",
} as const;

export const NAV_ITEMS = [
  { label: "Dashboard", href: ROUTES.DASHBOARD, icon: "LayoutDashboard" },
  { label: "Campaigns", href: ROUTES.CAMPAIGNS, icon: "Megaphone" },
  { label: "Agents", href: ROUTES.AGENTS, icon: "Bot" },
  { label: "Practice Lab", href: ROUTES.PRACTICE, icon: "FlaskConical" },
  { label: "AI Workforce", href: ROUTES.WORKFORCE, icon: "Gauge" },
  { label: "Calls", href: ROUTES.CALLS, icon: "Phone" },
  { label: "Customers", href: ROUTES.CUSTOMERS, icon: "Users" },
  { label: "Live Monitoring", href: ROUTES.MONITORING, icon: "Radio" },
  { label: "Operations", href: ROUTES.OPERATIONS, icon: "Activity" },
  { label: "Optimization", href: ROUTES.OPTIMIZATION, icon: "Sparkles" },
  { label: "Knowledge", href: ROUTES.KNOWLEDGE, icon: "BookOpen" },
  { label: "Knowledge IQ", href: ROUTES.KNOWLEDGE_INTELLIGENCE, icon: "BookOpen" },
  { label: "Cost Analytics", href: ROUTES.ANALYTICS_COSTS, icon: "BarChart3" },
  { label: "Voice Lab", href: ROUTES.VOICE, icon: "Mic" },
  { label: "Analytics", href: ROUTES.ANALYTICS, icon: "BarChart3" },
  { label: "Integrations", href: ROUTES.INTEGRATIONS, icon: "Plug" },
  { label: "Billing", href: ROUTES.BILLING, icon: "CreditCard" },
  { label: "Settings", href: ROUTES.SETTINGS, icon: "Settings" },
] as const;

export const AGENT_STATUSES = [
  "draft",
  "testing",
  "published",
  "deployed",
  "paused",
  "archived",
  "active",
] as const;
export const CALL_STATUSES = [
  "queued",
  "initiating",
  "initiated",
  "ringing",
  "in_progress",
  "completed",
  "failed",
  "cancelled",
] as const;
export const CALL_DIRECTIONS = ["inbound", "outbound"] as const;

export const ROLE_LABELS: Record<string, string> = {
  owner: "Owner",
  admin: "Admin",
  member: "Member",
};
