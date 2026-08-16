"use client";

import { useCallback } from "react";
import Link from "next/link";
import { Plus } from "lucide-react";
import { PageHeader } from "@/components/shared/page-header";
import { BackendPendingBanner, ErrorState } from "@/components/shared/status-states";
import { AgentList } from "@/components/features/agents/agent-list";
import { Button } from "@/components/ui/button";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useAuthStore } from "@/store/auth-store";
import { deleteAgent, listAgents } from "@/lib/api/services/agents";
import { ROUTES } from "@/lib/constants";
import { toast } from "@/hooks/use-toast";
import type { Agent } from "@/types";

export default function AgentsPage() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const fetchAgents = useCallback((token: string) => listAgents(token), []);
  const { data, loading, error, backendPending, refresh } = useAsyncQuery(fetchAgents);

  const handleDelete = async (agent: Agent) => {
    if (!accessToken) return;
    await deleteAgent(accessToken, agent.id);
    toast({ title: "Agent deleted", description: `"${agent.name}" has been removed.` });
    await refresh();
  };

  return (
    <div>
      <PageHeader
        title="AI Agents"
        description="Create and manage your AI voice agents."
        action={
          <Button asChild>
            <Link href={ROUTES.AGENT_NEW}>
              <Plus className="mr-2 h-4 w-4" />
              Create Agent
            </Link>
          </Button>
        }
      />

      {backendPending && (
        <div className="mb-6">
          <BackendPendingBanner feature="Agents API" message={error ?? undefined} />
        </div>
      )}

      {error && !backendPending && (
        <ErrorState message={error} onRetry={() => void refresh()} />
      )}

      {(backendPending || !error) && (
        <AgentList
          agents={data?.items ?? []}
          loading={loading}
          onDelete={backendPending ? undefined : handleDelete}
        />
      )}
    </div>
  );
}
