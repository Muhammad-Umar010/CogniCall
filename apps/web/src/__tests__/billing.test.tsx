import { fireEvent, render, screen } from "@testing-library/react";
import { BillingSection } from "@/components/features/billing/billing-section";
import { PlanCard } from "@/components/features/billing/plan-card";
import { formatUsdFromCents } from "@/lib/utils";
import type { Subscription, SubscriptionPlan } from "@/types";

const plans: SubscriptionPlan[] = [
  {
    id: "standard",
    name: "Standard",
    priceCents: 9999,
    displayPrice: "99.99",
    currency: "USD",
    interval: "month",
    intervalCount: 1,
    intervalLabel: "1 Month",
    features: ["Unlimited voice usage"],
    isTrial: false,
    usageUnlimited: true,
  },
  {
    id: "pro",
    name: "Pro",
    priceCents: 19999,
    displayPrice: "199.99",
    currency: "USD",
    interval: "month",
    intervalCount: 3,
    intervalLabel: "3 Months",
    features: ["Unlimited voice usage"],
    isTrial: false,
    usageUnlimited: true,
  },
  {
    id: "pro_plus",
    name: "Pro Plus",
    priceCents: 49999,
    displayPrice: "499.99",
    currency: "USD",
    interval: "month",
    intervalCount: 6,
    intervalLabel: "6 Months",
    features: ["Unlimited voice usage"],
    isTrial: false,
    usageUnlimited: true,
  },
  {
    id: "ultimate",
    name: "Ultimate",
    priceCents: 109999,
    displayPrice: "1,099.99",
    currency: "USD",
    interval: "year",
    intervalCount: 1,
    intervalLabel: "1 Year",
    features: ["Unlimited voice usage"],
    isTrial: false,
    usageUnlimited: true,
  },
];

const trialSubscription: Subscription = {
  subscriptionId: "sub-trial",
  planId: "free_trial",
  planName: "Free Trial",
  status: "trialing",
  provider: "stripe",
  amountCents: 0,
  displayPrice: "0.00",
  currency: "USD",
  intervalLabel: "1 Month",
  usageUnlimited: true,
  trialStart: "2026-08-01T00:00:00Z",
  trialEnd: "2026-09-01T00:00:00Z",
  cancelAtPeriodEnd: false,
  paymentProviderConfigured: false,
  configurationRequired: true,
};

describe("formatUsdFromCents", () => {
  it("formats integer cents without floating point", () => {
    expect(formatUsdFromCents(9999)).toBe("$99.99");
    expect(formatUsdFromCents(19999)).toBe("$199.99");
    expect(formatUsdFromCents(49999)).toBe("$499.99");
    expect(formatUsdFromCents(109999)).toBe("$1,099.99");
  });
});

describe("PlanCard", () => {
  it("renders plan name, interval, price, and unlimited usage", () => {
    render(
      <PlanCard
        name="Standard"
        priceCents={9999}
        currency="USD"
        intervalLabel="1 Month"
        features={["Unlimited voice usage"]}
      />
    );
    expect(screen.getByText("Standard")).toBeInTheDocument();
    expect(screen.getByText("$99.99")).toBeInTheDocument();
    expect(screen.getByText("1 Month")).toBeInTheDocument();
    expect(screen.getAllByText("Unlimited voice usage").length).toBeGreaterThan(0);
  });
});

describe("BillingSection", () => {
  it("shows loading state", () => {
    render(
      <BillingSection loading plans={[]} subscription={null} />
    );
    expect(screen.getByText("Loading billing...")).toBeInTheDocument();
  });

  it("shows error state", () => {
    render(
      <BillingSection error="Unable to load billing." plans={[]} subscription={null} />
    );
    expect(screen.getByText("Unable to load billing.")).toBeInTheDocument();
  });

  it("renders trial subscription and plans", () => {
    render(
      <BillingSection plans={plans} subscription={trialSubscription} />
    );
    expect(screen.getByText("Free Trial")).toBeInTheDocument();
    expect(screen.getByText("trialing")).toBeInTheDocument();
    expect(screen.getByText(/Trial ends:/)).toBeInTheDocument();
    expect(screen.getAllByText("1 Month").length).toBeGreaterThan(0);
    expect(screen.getByText("3 Months")).toBeInTheDocument();
    expect(screen.getByText("6 Months")).toBeInTheDocument();
    expect(screen.getByText("1 Year")).toBeInTheDocument();
    expect(screen.getByText("$99.99")).toBeInTheDocument();
    expect(screen.getByText("$199.99")).toBeInTheDocument();
    expect(screen.getByText("$499.99")).toBeInTheDocument();
    expect(screen.getByText("$1,099.99")).toBeInTheDocument();
    expect(screen.getAllByText("Unlimited voice usage").length).toBeGreaterThan(0);
    expect(screen.queryByText(/minute/i)).not.toBeInTheDocument();
  });

  it("shows configuration-required state", () => {
    render(
      <BillingSection plans={plans} subscription={trialSubscription} />
    );
    expect(screen.getByText("Payment configuration required")).toBeInTheDocument();
  });

  it("invokes upgrade selection", () => {
    const onSelectPlan = jest.fn();
    render(
      <BillingSection
        plans={plans}
        subscription={trialSubscription}
        onSelectPlan={onSelectPlan}
      />
    );
    fireEvent.click(screen.getAllByText("Select Plan")[0]);
    expect(onSelectPlan).toHaveBeenCalledWith("standard");
  });

  it("shows cancel action for an active trial", () => {
    const onCancel = jest.fn();
    render(
      <BillingSection
        plans={plans}
        subscription={trialSubscription}
        onCancel={onCancel}
      />
    );
    fireEvent.click(screen.getByText("Cancel subscription"));
    expect(onCancel).toHaveBeenCalled();
  });

  it("shows resume action when cancellation is scheduled", () => {
    const onResume = jest.fn();
    render(
      <BillingSection
        plans={plans}
        subscription={{
          ...trialSubscription,
          planId: "standard",
          planName: "Standard",
          status: "active",
          cancelAtPeriodEnd: true,
          configurationRequired: false,
        }}
        onResume={onResume}
      />
    );
    fireEvent.click(screen.getByText("Resume subscription"));
    expect(onResume).toHaveBeenCalled();
  });
});
