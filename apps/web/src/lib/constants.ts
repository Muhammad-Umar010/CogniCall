export const APP_NAME = "CogniCall";
export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";

export const ROUTES = {
  HOME: "/",
  LOGIN: "/login",
  REGISTER: "/register",
  AGENTS: "/agents",
  CALLS: "/calls",
  ANALYTICS: "/analytics",
  BILLING: "/billing",
  INTEGRATIONS: "/integrations",
  SETTINGS: "/settings",
} as const;

export const NAV_ITEMS = [
  { label: "Agents", href: ROUTES.AGENTS, icon: "Bot" },
  { label: "Calls", href: ROUTES.CALLS, icon: "Phone" },
  { label: "Analytics", href: ROUTES.ANALYTICS, icon: "BarChart3" },
  { label: "Integrations", href: ROUTES.INTEGRATIONS, icon: "Plug" },
  { label: "Billing", href: ROUTES.BILLING, icon: "CreditCard" },
  { label: "Settings", href: ROUTES.SETTINGS, icon: "Settings" },
] as const;
