import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";
import { toSubscriptionPlan } from "@/lib/api/transform";
import type { SubscriptionPlan } from "@/types";

export interface Subscription {
  subscriptionId: string;
  planId: string;
  status: string;
  provider: string;
  currentPeriodEnd?: string;
}

export async function listPlans(token: string): Promise<SubscriptionPlan[]> {
  const data = await api.get<unknown[] | { message: string }>(API_ENDPOINTS.BILLING.PLANS, {
    token,
  });
  const plans = assertNotStub<unknown[]>(data);
  return plans.map((plan) => toSubscriptionPlan(plan as Record<string, unknown>));
}

export async function getSubscription(token: string): Promise<Subscription> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.BILLING.SUBSCRIPTION,
    { token }
  );
  const raw = assertNotStub<Record<string, unknown>>(data);
  return {
    subscriptionId: String(raw.subscription_id ?? ""),
    planId: String(raw.plan_id ?? ""),
    status: String(raw.status ?? ""),
    provider: String(raw.provider ?? ""),
    currentPeriodEnd: raw.current_period_end ? String(raw.current_period_end) : undefined,
  };
}

export async function createCheckout(
  token: string,
  payload: { planId: string; successUrl: string; cancelUrl: string }
): Promise<{ checkoutUrl: string; sessionId: string; provider: string }> {
  const data = await api.post<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.BILLING.CHECKOUT,
    {
      plan_id: payload.planId,
      success_url: payload.successUrl,
      cancel_url: payload.cancelUrl,
    },
    { token }
  );
  const raw = assertNotStub<Record<string, unknown>>(data);
  return {
    checkoutUrl: String(raw.checkout_url ?? ""),
    sessionId: String(raw.session_id ?? ""),
    provider: String(raw.provider ?? ""),
  };
}

export async function getBillingPortal(token: string): Promise<{ portalUrl: string }> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.BILLING.PORTAL,
    { token }
  );
  const raw = assertNotStub<Record<string, unknown>>(data);
  return { portalUrl: String(raw.portal_url ?? "") };
}

export async function cancelSubscription(token: string): Promise<Subscription> {
  const data = await api.post<Record<string, unknown> | { message: string }>(
    "/billing/subscription/cancel",
    undefined,
    { token }
  );
  const raw = assertNotStub<Record<string, unknown>>(data);
  return {
    subscriptionId: String(raw.subscription_id ?? ""),
    planId: String(raw.plan_id ?? ""),
    status: String(raw.status ?? ""),
    provider: String(raw.provider ?? ""),
    currentPeriodEnd: raw.current_period_end ? String(raw.current_period_end) : undefined,
  };
}
