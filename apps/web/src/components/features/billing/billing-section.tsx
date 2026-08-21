"use client";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { PlanCard } from "@/components/features/billing/plan-card";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { formatUsdFromCents } from "@/lib/utils";
import type { Subscription, SubscriptionPlan } from "@/types";

function statusLabel(status: string): string {
  return status.replaceAll("_", " ");
}

function formatDate(value?: string): string {
  if (!value) return "—";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return "—";
  return parsed.toLocaleDateString();
}

export interface BillingSectionProps {
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  plans: SubscriptionPlan[];
  subscription: Subscription | null;
  checkoutPlanId?: string | null;
  actionLoading?: boolean;
  onSelectPlan?: (planId: string) => void;
  onCancel?: () => void;
  onResume?: () => void;
  onManageBilling?: () => void;
}

export function BillingSection({
  loading,
  error,
  onRetry,
  plans,
  subscription,
  checkoutPlanId,
  actionLoading,
  onSelectPlan,
  onCancel,
  onResume,
  onManageBilling,
}: BillingSectionProps) {
  if (loading) {
    return <LoadingState message="Loading billing..." />;
  }

  if (error) {
    return <ErrorState message={error} onRetry={onRetry} />;
  }

  if (!subscription) {
    return <ErrorState message="Subscription details are unavailable." onRetry={onRetry} />;
  }

  const isTrial = subscription.status === "trialing" || subscription.planId === "free_trial";
  const canCancel =
    ["trialing", "active", "past_due", "payment_failed"].includes(subscription.status) &&
    !subscription.cancelAtPeriodEnd;
  const canResume = subscription.cancelAtPeriodEnd && subscription.status !== "expired";

  return (
    <div>
      {subscription.configurationRequired && (
        <Alert className="mb-6 border-amber-200 bg-amber-50 text-amber-950 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-100">
          <AlertTitle>Payment configuration required</AlertTitle>
          <AlertDescription>
            Checkout is unavailable until Stripe credentials are configured. Your trial and
            subscription status are still tracked honestly on the server.
          </AlertDescription>
        </Alert>
      )}

      <Card className="mb-8">
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Current Subscription</CardTitle>
          <Badge>{statusLabel(subscription.status || "unknown")}</Badge>
        </CardHeader>
        <CardContent className="space-y-2">
          <p className="text-sm text-muted-foreground">
            Plan:{" "}
            <span className="font-medium text-foreground">
              {subscription.planName || subscription.planId || "—"}
            </span>
          </p>
          {isTrial && (
            <p className="text-sm text-muted-foreground">
              Trial status: {subscription.status === "trialing" ? "Active trial" : statusLabel(subscription.status)}
            </p>
          )}
          {subscription.trialEnd && (
            <p className="text-sm text-muted-foreground">
              Trial ends: {formatDate(subscription.trialEnd)}
            </p>
          )}
          <p className="text-sm text-muted-foreground">
            Billing period: {subscription.intervalLabel || subscription.billingInterval || "—"}
          </p>
          <p className="text-sm text-muted-foreground">
            Price: {formatUsdFromCents(subscription.amountCents)} {subscription.currency}
          </p>
          {subscription.currentPeriodEnd && (
            <p className="text-sm text-muted-foreground">
              Current period ends: {formatDate(subscription.currentPeriodEnd)}
            </p>
          )}
          <p className="text-sm font-medium text-foreground">Unlimited voice usage</p>
          <div className="flex flex-wrap gap-2 pt-2">
            {onManageBilling && (
              <Button variant="outline" size="sm" onClick={onManageBilling} disabled={actionLoading}>
                Manage billing
              </Button>
            )}
            {canCancel && onCancel && (
              <Button variant="outline" size="sm" onClick={onCancel} disabled={actionLoading}>
                Cancel subscription
              </Button>
            )}
            {canResume && onResume && (
              <Button variant="outline" size="sm" onClick={onResume} disabled={actionLoading}>
                Resume subscription
              </Button>
            )}
          </div>
        </CardContent>
      </Card>

      <h2 className="mb-4 text-lg font-semibold">Available Plans</h2>
      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
        {plans.map((plan) => (
          <PlanCard
            key={plan.id}
            name={plan.name}
            priceCents={plan.priceCents}
            currency={plan.currency}
            intervalLabel={plan.intervalLabel}
            features={plan.features}
            usageUnlimited={plan.usageUnlimited}
            isCurrent={plan.id === subscription.planId}
            selecting={checkoutPlanId === plan.id}
            onSelect={
              plan.id === subscription.planId || !onSelectPlan
                ? undefined
                : () => onSelectPlan(plan.id)
            }
          />
        ))}
      </div>

      {plans.length === 0 && (
        <p className="text-sm text-muted-foreground">No plans available.</p>
      )}
    </div>
  );
}
