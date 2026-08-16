"use client";

import Link from "next/link";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { ROUTES } from "@/lib/constants";

interface AgentCardProps {
  id: string;
  name: string;
  description?: string;
  status: string;
  isActive: boolean;
  actions?: React.ReactNode;
}

export function AgentCard({ id, name, description, status, isActive, actions }: AgentCardProps) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between space-y-0">
        <div className="space-y-1">
          <CardTitle className="text-lg">
            <Link href={ROUTES.AGENT_DETAIL(id)} className="hover:underline">
              {name}
            </Link>
          </CardTitle>
          {description && <CardDescription>{description}</CardDescription>}
        </div>
        <Badge variant={isActive ? "success" : "secondary"}>{status}</Badge>
      </CardHeader>
      {actions && <CardContent className="flex gap-2">{actions}</CardContent>}
    </Card>
  );
}

export function AgentListSkeleton() {
  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
      {Array.from({ length: 3 }).map((_, i) => (
        <Skeleton key={i} className="h-32 w-full" />
      ))}
    </div>
  );
}
