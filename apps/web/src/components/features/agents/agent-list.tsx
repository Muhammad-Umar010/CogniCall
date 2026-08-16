"use client";

import { useState } from "react";
import Link from "next/link";
import { Pencil, Trash2 } from "lucide-react";
import { AgentCard, AgentListSkeleton } from "@/components/features/agents/agent-card";
import { EmptyState } from "@/components/shared/empty-state";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ROUTES } from "@/lib/constants";
import type { Agent } from "@/types";

interface AgentListProps {
  agents: Agent[];
  loading?: boolean;
  onDelete?: (agent: Agent) => Promise<void>;
}

export function AgentList({ agents, loading, onDelete }: AgentListProps) {
  const [deleting, setDeleting] = useState<Agent | null>(null);
  const [deleteLoading, setDeleteLoading] = useState(false);

  if (loading) {
    return <AgentListSkeleton />;
  }

  if (agents.length === 0) {
    return (
      <EmptyState
        title="No agents yet"
        description="Create your first AI voice agent to start handling calls."
        action={
          <Button asChild>
            <Link href={ROUTES.AGENT_NEW}>Create Agent</Link>
          </Button>
        }
      />
    );
  }

  const handleDelete = async () => {
    if (!deleting || !onDelete) return;
    setDeleteLoading(true);
    try {
      await onDelete(deleting);
      setDeleting(null);
    } finally {
      setDeleteLoading(false);
    }
  };

  return (
    <>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {agents.map((agent) => (
          <AgentCard
            key={agent.id}
            id={agent.id}
            name={agent.name}
            description={agent.description}
            status={agent.status}
            isActive={agent.isActive}
            actions={
              <>
                <Button variant="outline" size="sm" asChild>
                  <Link href={ROUTES.AGENT_DETAIL(agent.id)}>
                    <Pencil className="mr-1 h-3 w-3" />
                    Edit
                  </Link>
                </Button>
                {onDelete && (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setDeleting(agent)}
                    className="text-destructive hover:text-destructive"
                  >
                    <Trash2 className="mr-1 h-3 w-3" />
                    Delete
                  </Button>
                )}
              </>
            }
          />
        ))}
      </div>

      <Dialog open={!!deleting} onOpenChange={(open) => !open && setDeleting(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete agent</DialogTitle>
            <DialogDescription>
              Are you sure you want to delete &quot;{deleting?.name}&quot;? This action cannot be
              undone.
            </DialogDescription>
          </DialogHeader>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setDeleting(null)} disabled={deleteLoading}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={handleDelete} disabled={deleteLoading}>
              {deleteLoading ? "Deleting..." : "Delete"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
