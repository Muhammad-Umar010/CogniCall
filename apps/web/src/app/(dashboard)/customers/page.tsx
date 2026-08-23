"use client";

import { useCallback } from "react";
import Link from "next/link";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { listCustomers, type CustomerSummary } from "@/lib/api/services/customers";
import { ROUTES } from "@/lib/constants";

export default function CustomersPage() {
  const fetchCustomers = useCallback((token: string) => listCustomers(token), []);
  const { data, loading, error, refresh } = useAsyncQuery(fetchCustomers);

  return (
    <div>
      <PageHeader
        title="Customers"
        description="Persistent customer 360 context, lifecycle, and autonomous journeys."
      />
      {loading && <LoadingState message="Loading customers..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {!loading && !error && (data?.items.length ?? 0) === 0 && (
        <div className="rounded-lg border p-12 text-center text-sm text-muted-foreground">
          No customers yet. Customers are created from calls, campaigns, or an explicit upsert.
        </div>
      )}
      {!loading && !error && (
        <div className="grid gap-4 md:grid-cols-2">
          {(data?.items ?? []).map((customer: CustomerSummary) => (
            <Link key={customer.id} href={ROUTES.CUSTOMER_DETAIL(customer.id)}>
              <Card>
                <CardHeader className="flex flex-row items-center justify-between">
                  <CardTitle className="text-base">{customer.display_name || customer.phone_number}</CardTitle>
                  <Badge variant="secondary">{customer.lifecycle_state}</Badge>
                </CardHeader>
                <CardContent className="text-sm text-muted-foreground">
                  <p>{customer.phone_number}</p>
                  {customer.email && <p>{customer.email}</p>}
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
