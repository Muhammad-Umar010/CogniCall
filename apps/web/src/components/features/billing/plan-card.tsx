"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

interface PlanCardProps {
  name: string;
  price: number;
  currency: string;
  interval: string;
  features: string[];
  isCurrent?: boolean;
  onSelect?: () => void;
}

export function PlanCard({
  name,
  price,
  currency,
  interval,
  features,
  isCurrent,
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
          {new Intl.NumberFormat("en-US", { style: "currency", currency }).format(price)} / {interval}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <ul className="space-y-1 text-sm text-muted-foreground">
          {features.map((feature) => (
            <li key={feature}>• {feature}</li>
          ))}
        </ul>
        <Button onClick={onSelect} disabled={isCurrent || !onSelect} className="w-full">
          {isCurrent ? "Current Plan" : "Select Plan"}
        </Button>
      </CardContent>
    </Card>
  );
}
