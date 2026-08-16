"use client";

import Link from "next/link";
import { formatDuration } from "@cognicall/shared";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/shared/empty-state";
import { ROUTES } from "@/lib/constants";
import type { Call } from "@/types";

interface CallListProps {
  calls: Call[];
  loading?: boolean;
}

function formatDate(dateStr: string) {
  if (!dateStr) return "—";
  try {
    return new Intl.DateTimeFormat("en-US", {
      dateStyle: "medium",
      timeStyle: "short",
    }).format(new Date(dateStr));
  } catch {
    return dateStr;
  }
}

function statusVariant(status: Call["status"]) {
  if (status === "completed") return "success" as const;
  if (status === "failed") return "destructive" as const;
  if (status === "in_progress") return "default" as const;
  return "secondary" as const;
}

export function CallList({ calls, loading }: CallListProps) {
  if (loading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton key={i} className="h-16 w-full" />
        ))}
      </div>
    );
  }

  if (calls.length === 0) {
    return (
      <EmptyState
        title="No calls found"
        description="Calls will appear here once your agents start handling conversations."
      />
    );
  }

  return (
    <div className="rounded-lg border">
      <div className="grid grid-cols-[1fr_auto_auto_auto_auto_auto] gap-4 border-b bg-muted/50 px-4 py-3 text-xs font-medium text-muted-foreground">
        <span>Call</span>
        <span>Provider</span>
        <span>Direction</span>
        <span>Status</span>
        <span>Duration</span>
        <span>Date</span>
      </div>
      {calls.map((call) => (
        <Link
          key={call.id}
          href={ROUTES.CALL_DETAIL(call.id)}
          className="grid grid-cols-[1fr_auto_auto_auto_auto_auto] items-center gap-4 border-b px-4 py-3 text-sm last:border-b-0 hover:bg-muted/30"
        >
          <div>
            <p className="font-medium">{call.phoneNumber || call.id.slice(0, 8)}</p>
            <p className="text-xs text-muted-foreground">
              Agent: {call.agentId.slice(0, 8)}
              {call.failureReason ? ` · ${call.failureReason}` : ""}
            </p>
          </div>
          <Badge variant="outline">{call.provider || "—"}</Badge>
          <Badge variant="outline">{call.direction}</Badge>
          <Badge variant={statusVariant(call.status)}>{call.status.replace("_", " ")}</Badge>
          <span className="text-muted-foreground">
            {call.durationSeconds != null ? formatDuration(call.durationSeconds) : "—"}
          </span>
          <span className="text-muted-foreground">{formatDate(call.createdAt)}</span>
        </Link>
      ))}
    </div>
  );
}

export function CallListPagination({
  page,
  pages,
  onPageChange,
}: {
  page: number;
  pages: number;
  onPageChange: (page: number) => void;
}) {
  if (pages <= 1) return null;

  return (
    <div className="mt-4 flex items-center justify-between">
      <p className="text-sm text-muted-foreground">
        Page {page} of {pages}
      </p>
      <div className="flex gap-2">
        <Button
          variant="outline"
          size="sm"
          onClick={() => onPageChange(page - 1)}
          disabled={page <= 1}
        >
          Previous
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() => onPageChange(page + 1)}
          disabled={page >= pages}
        >
          Next
        </Button>
      </div>
    </div>
  );
}
