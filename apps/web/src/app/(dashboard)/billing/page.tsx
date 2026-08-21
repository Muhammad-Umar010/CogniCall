"use client";

import { useCallback, useState } from "react";
import { PageHeader } from "@/components/shared/page-header";
import { BillingSection } from "@/components/features/billing/billing-section";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useAuthStore } from "@/store/auth-store";
import {
  cancelSubscription,
  createCheckout,
  getBillingPortal,
  getSubscription,
  listPlans,
  resumeSubscription,
} from "@/lib/api/services/billing";
import { ApiError } from "@/lib/api/errors";
import { ROUTES } from "@/lib/constants";
import { toast } from "@/hooks/use-toast";

interface BillingData {
  plans: Awaited<ReturnType<typeof listPlans>>;
  subscription: Awaited<ReturnType<typeof getSubscription>>;
}

export default function BillingPage() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const [checkoutLoading, setCheckoutLoading] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState(false);

  const fetchBilling = useCallback(async (token: string): Promise<BillingData> => {
    const [plans, subscription] = await Promise.all([
      listPlans(token),
      getSubscription(token),
    ]);
    return { plans, subscription };
  }, []);

  const { data, loading, error, refresh } = useAsyncQuery<BillingData>(fetchBilling);

  const handleSelectPlan = async (planId: string) => {
    if (!accessToken) return;
    setCheckoutLoading(planId);
    try {
      const origin = window.location.origin;
      const checkout = await createCheckout(accessToken, {
        planId,
        successUrl: `${origin}${ROUTES.BILLING}?checkout=success`,
        cancelUrl: `${origin}${ROUTES.BILLING}?checkout=cancelled`,
      });
      if (checkout.status === "configuration_required") {
        toast({
          title: "Payment configuration required",
          description: checkout.message || "Stripe credentials are not configured.",
          variant: "destructive",
        });
        await refresh();
        return;
      }
      if (checkout.checkoutUrl) {
        window.location.href = checkout.checkoutUrl;
      } else {
        toast({
          title: "Checkout unavailable",
          description: "No checkout URL was returned.",
          variant: "destructive",
        });
      }
    } catch (err) {
      toast({
        title: "Checkout failed",
        description: err instanceof ApiError ? err.message : "Please try again.",
        variant: "destructive",
      });
    } finally {
      setCheckoutLoading(null);
    }
  };

  const handleManageBilling = async () => {
    if (!accessToken) return;
    setActionLoading(true);
    try {
      const portal = await getBillingPortal(accessToken);
      if (portal.status === "configuration_required") {
        toast({
          title: "Payment configuration required",
          description: portal.message || "Stripe credentials are not configured.",
          variant: "destructive",
        });
        return;
      }
      if (portal.portalUrl) {
        window.location.href = portal.portalUrl;
      }
    } catch (err) {
      toast({
        title: "Portal unavailable",
        description: err instanceof ApiError ? err.message : "Please try again.",
        variant: "destructive",
      });
    } finally {
      setActionLoading(false);
    }
  };

  const handleCancel = async () => {
    if (!accessToken) return;
    setActionLoading(true);
    try {
      await cancelSubscription(accessToken);
      toast({ title: "Subscription updated", description: "Your subscription has been cancelled." });
      await refresh();
    } catch (err) {
      toast({
        title: "Cancellation failed",
        description: err instanceof ApiError ? err.message : "Please try again.",
        variant: "destructive",
      });
    } finally {
      setActionLoading(false);
    }
  };

  const handleResume = async () => {
    if (!accessToken) return;
    setActionLoading(true);
    try {
      await resumeSubscription(accessToken);
      toast({ title: "Subscription resumed", description: "Your subscription will continue." });
      await refresh();
    } catch (err) {
      toast({
        title: "Resume failed",
        description: err instanceof ApiError ? err.message : "Please try again.",
        variant: "destructive",
      });
    } finally {
      setActionLoading(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Billing"
        description="Manage your subscription. Voice usage is unlimited on every plan."
      />
      <BillingSection
        loading={loading}
        error={error}
        onRetry={() => void refresh()}
        plans={data?.plans ?? []}
        subscription={data?.subscription ?? null}
        checkoutPlanId={checkoutLoading}
        actionLoading={actionLoading}
        onSelectPlan={handleSelectPlan}
        onCancel={handleCancel}
        onResume={handleResume}
        onManageBilling={handleManageBilling}
      />
    </div>
  );
}
