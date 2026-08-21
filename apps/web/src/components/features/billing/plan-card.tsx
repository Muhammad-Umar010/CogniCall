"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { formatUsdFromCents } from "@/lib/utils";

interface PlanCardProps {
  name: string;
  priceCents: number;
  currency: string;
  intervalLabel: string;
  features: string[];
  usageUnlimited?: boolean;
  isCurrent?: boolean;
  selecting?: boolean;
  onSelect?: () => void;
}

export function PlanCard({
  name,
  priceCents,
  intervalLabel,
  features,
  usageUnlimited = true,
  isCurrent,
  selecting,
  onSelect,
}: PlanCardProps) {
  return (
    <Card className={isCurrent ? "border-primary" : ""}>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle>{name}</CardTitle>
          {isCurrent && <Badge>Current</Badge>}
        </div>
        <CardDescription>
          <span className="block text-2xl font-semibold text-foreground">
            {formatUsdFromCents(priceCents)}
          </span>
          <span>{intervalLabel}</span>
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {usageUnlimited && (
          <p className="text-sm font-medium text-foreground">Unlimited voice usage</p>
        )}
        <ul className="space-y-1 text-sm text-muted-foreground">
          {features.map((feature) => (
            <li key={feature}>• {feature}</li>
          ))}
        </ul>
        <Button
          onClick={onSelect}
          disabled={isCurrent || !onSelect || selecting}
          className="w-full"
        >
          {isCurrent ? "Current Plan" : selecting ? "Starting checkout..." : "Select Plan"}
        </Button>
      </CardContent>
    </Card>
  );
}
