export default function BillingPage() {
  return (
    <div>
      <h1 className="text-3xl font-bold">Billing</h1>
      <p className="mt-2 text-muted-foreground">
        Manage your subscription and payment methods.
      </p>
      {/* TODO: Implement billing UI with pluggable payment provider checkout */}
    </div>
  );
}
