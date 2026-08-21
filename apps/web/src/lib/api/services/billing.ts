import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";
import { toSubscriptionPlan } from "@/lib/api/transform";
import type { Subscription, SubscriptionPlan } from "@/types";

function toSubscription(raw: Record<string, unknown>): Subscription {
  return {
    id: raw.id ? String(raw.id) : undefined,
    subscriptionId: String(raw.subscription_id ?? ""),
    planId: String(raw.plan_id ?? ""),
    planName: String(raw.plan_name ?? ""),
    status: String(raw.status ?? ""),
    provider: String(raw.provider ?? ""),
    amountCents: Number(raw.amount_cents ?? 0),
    displayPrice: String(raw.display_price ?? "0.00"),
    currency: String(raw.currency ?? "USD"),
    billingInterval: raw.billing_interval ? String(raw.billing_interval) : undefined,
    intervalCount: raw.interval_count != null ? Number(raw.interval_count) : undefined,
    intervalLabel: raw.interval_label ? String(raw.interval_label) : undefined,
    usageUnlimited: raw.usage_unlimited !== false,
    trialStart: raw.trial_start ? String(raw.trial_start) : undefined,
    trialEnd: raw.trial_end ? String(raw.trial_end) : undefined,
    currentPeriodStart: raw.current_period_start ? String(raw.current_period_start) : undefined,
    currentPeriodEnd: raw.current_period_end ? String(raw.current_period_end) : undefined,
    cancelAtPeriodEnd: Boolean(raw.cancel_at_period_end),
    cancelledAt: raw.cancelled_at ? String(raw.cancelled_at) : undefined,
    gracePeriodEnd: raw.grace_period_end ? String(raw.grace_period_end) : undefined,
    paymentProviderConfigured: Boolean(raw.payment_provider_configured),
    configurationRequired: Boolean(raw.configuration_required),
  };
}

export type { Subscription };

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
  return toSubscription(assertNotStub<Record<string, unknown>>(data));
}

export async function createCheckout(
  token: string,
  payload: { planId: string; successUrl: string; cancelUrl: string }
): Promise<{
  status: string;
  checkoutUrl: string | null;
  sessionId: string | null;
  provider: string;
  message?: string;
}> {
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
    status: String(raw.status ?? ""),
    checkoutUrl: raw.checkout_url ? String(raw.checkout_url) : null,
    sessionId: raw.session_id ? String(raw.session_id) : null,
    provider: String(raw.provider ?? ""),
    message: raw.message ? String(raw.message) : undefined,
  };
}

export async function getBillingPortal(token: string): Promise<{
  status: string;
  portalUrl: string | null;
  message?: string;
}> {
  const data = await api.get<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.BILLING.PORTAL,
    { token }
  );
  const raw = assertNotStub<Record<string, unknown>>(data);
  return {
    status: String(raw.status ?? ""),
    portalUrl: raw.portal_url ? String(raw.portal_url) : null,
    message: raw.message ? String(raw.message) : undefined,
  };
}

export async function cancelSubscription(token: string): Promise<Subscription> {
  const data = await api.post<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.BILLING.CANCEL,
    undefined,
    { token }
  );
  return toSubscription(assertNotStub<Record<string, unknown>>(data));
}

export async function resumeSubscription(token: string): Promise<Subscription> {
  const data = await api.post<Record<string, unknown> | { message: string }>(
    API_ENDPOINTS.BILLING.RESUME,
    undefined,
    { token }
  );
  return toSubscription(assertNotStub<Record<string, unknown>>(data));
}
