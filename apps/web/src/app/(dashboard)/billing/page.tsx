"use client";

import { useCallback, useState } from "react";
import { PageHeader } from "@/components/shared/page-header";
import {
  BackendPendingBanner,
  ErrorState,
  LoadingState,
} from "@/components/shared/status-states";
import { PlanCard } from "@/components/features/billing/plan-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useAuthStore } from "@/store/auth-store";
import {
  createCheckout,
  getBillingPortal,
  getSubscription,
  listPlans,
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

  const fetchBilling = useCallback(async (token: string): Promise<BillingData> => {
    const [plans, subscription] = await Promise.all([
      listPlans(token),
      getSubscription(token),
    ]);
    return { plans, subscription };
  }, []);

  const { data, loading, error, backendPending, refresh } =
    useAsyncQuery<BillingData>(fetchBilling);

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
    try {
      const portal = await getBillingPortal(accessToken);
      if (portal.portalUrl) {
        window.location.href = portal.portalUrl;
      }
    } catch (err) {
      toast({
        title: "Portal unavailable",
        description: err instanceof ApiError ? err.message : "Please try again.",
        variant: "destructive",
      });
    }
  };

  return (
    <div>
      <PageHeader
        title="Billing"
        description="Manage your subscription and payment methods."
      />

      {backendPending && (
        <div className="mb-6">
          <BackendPendingBanner feature="Billing API" message={error ?? undefined} />
        </div>
      )}

      {loading && !backendPending && <LoadingState message="Loading billing..." />}

      {error && !backendPending && !loading && (
        <ErrorState message={error} onRetry={() => void refresh()} />
      )}

      {!loading && !error && !backendPending && data && (
        <>
          <Card className="mb-8">
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>Current Subscription</CardTitle>
              <Badge>{data.subscription.status || "unknown"}</Badge>
            </CardHeader>
            <CardContent className="space-y-2">
              <p className="text-sm text-muted-foreground">
                Plan: <span className="font-medium text-foreground">{data.subscription.planId || "—"}</span>
              </p>
              <p className="text-sm text-muted-foreground">
                Provider: {data.subscription.provider || "—"}
              </p>
              {data.subscription.currentPeriodEnd && (
                <p className="text-sm text-muted-foreground">
                  Renews: {new Date(data.subscription.currentPeriodEnd).toLocaleDateString()}
                </p>
              )}
              <Button variant="outline" size="sm" onClick={handleManageBilling} className="mt-2">
                Manage billing
              </Button>
            </CardContent>
          </Card>

          <h2 className="mb-4 text-lg font-semibold">Available Plans</h2>
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {data.plans.map((plan) => (
              <PlanCard
                key={plan.id}
                name={plan.name}
                price={plan.price}
                currency={plan.currency}
                interval={plan.interval}
                features={plan.features}
                isCurrent={plan.id === data.subscription.planId}
                onSelect={
                  plan.id === data.subscription.planId
                    ? undefined
                    : () => handleSelectPlan(plan.id)
                }
              />
            ))}
          </div>

          {data.plans.length === 0 && (
            <p className="text-sm text-muted-foreground">No plans available.</p>
          )}
        </>
      )}

      {checkoutLoading && (
        <LoadingState message="Redirecting to checkout..." />
      )}
    </div>
  );
}
