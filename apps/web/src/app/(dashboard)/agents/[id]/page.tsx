"use client";

import { useCallback, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { PageHeader } from "@/components/shared/page-header";
import {
  BackendPendingBanner,
  ErrorState,
  LoadingState,
} from "@/components/shared/status-states";
import { AgentForm, type AgentFormValues } from "@/components/features/agents/agent-form";
import { AgentDeployPanel } from "@/components/features/agents/agent-deploy-panel";
import { Button } from "@/components/ui/button";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useAuthStore } from "@/store/auth-store";
import { getAgent, pauseAgent, publishAgent, updateAgent } from "@/lib/api/services/agents";
import { ApiError } from "@/lib/api/errors";
import { ROUTES } from "@/lib/constants";
import { toast } from "@/hooks/use-toast";

export default function AgentDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const accessToken = useAuthStore((s) => s.accessToken);
  const [saving, setSaving] = useState(false);

  const fetchAgent = useCallback((token: string) => getAgent(token, id), [id]);
  const { data: agent, loading, error, backendPending, refresh } = useAsyncQuery(fetchAgent);

  const handleSubmit = async (values: AgentFormValues) => {
    if (!accessToken) return;
    setSaving(true);
    try {
      await updateAgent(accessToken, id, {
        name: values.name,
        description: values.description || undefined,
        voiceId: values.voiceId || undefined,
        systemPrompt: values.systemPrompt || undefined,
        language: values.language || undefined,
        greeting: values.greeting || undefined,
        personality: values.personality || undefined,
        speakingStyle: values.speakingStyle || undefined,
        responseBehavior: values.responseBehavior || undefined,
        interruptionSensitivity: values.interruptionSensitivity || undefined,
        silenceTimeoutSeconds: values.silenceTimeoutSeconds
          ? Number(values.silenceTimeoutSeconds)
          : undefined,
        maxCallDurationSeconds: values.maxCallDurationSeconds
          ? Number(values.maxCallDurationSeconds)
          : undefined,
        status: values.status,
        isActive: values.isActive,
      });
      toast({ title: "Agent updated", description: "Changes saved successfully." });
      await refresh();
    } catch (err) {
      toast({
        title: "Failed to update agent",
        description: err instanceof ApiError ? err.message : "Please try again.",
        variant: "destructive",
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <PageHeader
        title={agent?.name ?? "Edit Agent"}
        description="Update agent configuration, publish a snapshot, and deploy to campaigns."
        action={
          accessToken && agent ? (
            <div className="flex gap-2">
              <Button variant="outline" asChild>
                <Link href={ROUTES.AGENT_PERFORMANCE(id)}>Performance</Link>
              </Button>
              <Button variant="outline" asChild>
                <Link href={ROUTES.AGENT_VERSIONS(id)}>Versions</Link>
              </Button>
              <Button
                variant="outline"
                onClick={async () => {
                  await publishAgent(accessToken, id);
                  toast({ title: "Agent published" });
                  await refresh();
                }}
              >
                Publish
              </Button>
              <Button
                variant="outline"
                onClick={async () => {
                  await pauseAgent(accessToken, id);
                  toast({ title: "Agent paused" });
                  await refresh();
                }}
              >
                Pause
              </Button>
            </div>
          ) : undefined
        }
      />

      {backendPending && (
        <div className="mb-6">
          <BackendPendingBanner feature="Agent details" message={error ?? undefined} />
        </div>
      )}

      {loading && <LoadingState message="Loading agent..." />}

      {error && !backendPending && !loading && (
        <ErrorState message={error} onRetry={() => void refresh()} />
      )}

      {!loading && agent && !backendPending && (
        <>
          <AgentForm
            initialValues={{
              name: agent.name,
              description: agent.description ?? "",
              voiceId: agent.voiceId ?? "",
              systemPrompt: "",
              language: agent.language ?? "en",
              greeting: agent.greeting ?? "",
              personality: agent.personality ?? "",
              speakingStyle: String(agent.operatingConfig?.speaking_style ?? agent.conversationStyle ?? ""),
              responseBehavior: String(agent.operatingConfig?.response_behavior ?? ""),
              interruptionSensitivity: String(agent.operatingConfig?.interruption_sensitivity ?? "medium"),
              silenceTimeoutSeconds: String(agent.operatingConfig?.silence_timeout_seconds ?? "1.2"),
              maxCallDurationSeconds: String(agent.operatingConfig?.max_call_duration_seconds ?? "600"),
              isActive: agent.isActive,
              status: agent.status,
            }}
            onSubmit={handleSubmit}
            submitLabel="Save Changes"
            loading={saving}
          />
          {accessToken && (
            <AgentDeployPanel accessToken={accessToken} agent={agent} onDeployed={() => void refresh()} />
          )}
        </>
      )}
    </div>
  );
}
