"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { PageHeader } from "@/components/shared/page-header";
import { BackendPendingBanner } from "@/components/shared/status-states";
import { AgentForm, type AgentFormValues } from "@/components/features/agents/agent-form";
import { useAuthStore } from "@/store/auth-store";
import { createAgent } from "@/lib/api/services/agents";
import { BackendNotImplementedError, ApiError } from "@/lib/api/errors";
import { ROUTES } from "@/lib/constants";
import { toast } from "@/hooks/use-toast";

export default function NewAgentPage() {
  const router = useRouter();
  const accessToken = useAuthStore((s) => s.accessToken);
  const [loading, setLoading] = useState(false);
  const [backendPending, setBackendPending] = useState(false);

  const handleSubmit = async (values: AgentFormValues) => {
    if (!accessToken) return;
    setLoading(true);
    setBackendPending(false);
    try {
      const agent = await createAgent(accessToken, {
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
      });
      if (values.status !== "draft" || values.isActive) {
        const { updateAgent } = await import("@/lib/api/services/agents");
        await updateAgent(accessToken, agent.id, {
          status: values.status,
          isActive: values.isActive,
        });
      }
      toast({ title: "Agent created", description: `"${values.name}" is ready.` });
      router.push(ROUTES.AGENT_DETAIL(agent.id));
    } catch (err) {
      if (err instanceof BackendNotImplementedError) {
        setBackendPending(true);
      } else {
        toast({
          title: "Failed to create agent",
          description: err instanceof ApiError ? err.message : "Please try again.",
          variant: "destructive",
        });
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <PageHeader title="Create Agent" description="Configure a new AI voice agent." />
      {backendPending && (
        <div className="mb-6">
          <BackendPendingBanner feature="Agent creation" />
        </div>
      )}
      <AgentForm onSubmit={handleSubmit} submitLabel="Create Agent" loading={loading} />
    </div>
  );
}
