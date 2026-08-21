"use client";

import { useCallback, useState } from "react";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useAuthStore } from "@/store/auth-store";
import { listAgents } from "@/lib/api/services/agents";
import {
  createPracticeSession,
  evaluatePractice,
  listPracticeSessions,
  runPracticeTurn,
  type PracticeEvaluation,
  type PracticeSession,
} from "@/lib/api/services/practice";
import { toast } from "@/hooks/use-toast";

export default function PracticeLabPage() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const [session, setSession] = useState<PracticeSession | null>(null);
  const [message, setMessage] = useState("");
  const [evaluation, setEvaluation] = useState<PracticeEvaluation | null>(null);
  const fetchData = useCallback(async (token: string) => {
    const [agents, sessions] = await Promise.all([listAgents(token), listPracticeSessions(token)]);
    return { agents, sessions };
  }, []);
  const { data, loading, error, refresh } = useAsyncQuery(fetchData);

  const startSession = async (agentId: string) => {
    if (!accessToken) return;
    const created = await createPracticeSession(accessToken, agentId);
    setSession(created);
    setEvaluation(null);
    toast({ title: "Practice session started" });
    await refresh();
  };

  const sendTurn = async () => {
    if (!accessToken || !session || !message.trim()) return;
    const result = await runPracticeTurn(accessToken, session.id, message.trim());
    if (result.configurationRequired?.length) {
      toast({
        title: "Configuration required",
        description: result.configurationRequired.join(", "),
        variant: "destructive",
      });
    }
    setSession(result.session);
    setMessage("");
  };

  const runEval = async () => {
    if (!accessToken || !session) return;
    const result = await evaluatePractice(accessToken, session.id);
    setEvaluation(result);
    if (result.status === "configuration_required") {
      toast({
        title: "Evaluation unavailable",
        description: result.errorMessage ?? "LLM provider is not configured",
        variant: "destructive",
      });
    }
  };

  return (
    <div>
      <PageHeader
        title="Practice Lab"
        description="Train and evaluate AI agents in isolation. Practice never writes production calls or CRM records."
      />
      {loading && <LoadingState message="Loading practice lab..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {!loading && data && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Start a session</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {(data.agents.items ?? []).map((agent) => (
                <div key={agent.id} className="flex items-center justify-between rounded-md border p-3">
                  <span>{agent.name}</span>
                  <Button variant="outline" onClick={() => void startSession(agent.id)}>
                    Practice
                  </Button>
                </div>
              ))}
              {(data.agents.items ?? []).length === 0 && (
                <p className="text-sm text-muted-foreground">Create an agent to start practicing.</p>
              )}
              {(data.sessions ?? []).length > 0 && (
                <div className="pt-4">
                  <p className="mb-2 text-sm font-medium">Recent sessions</p>
                  {data.sessions.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      className="mb-2 block w-full rounded-md border p-2 text-left text-sm"
                      onClick={() => setSession(item)}
                    >
                      {item.status} · {item.createdAt}
                    </button>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>{session ? "Conversation" : "No active session"}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {(session?.transcript ?? []).map((turn, index) => (
                <div key={`${turn.role}-${index}`} className="rounded-md border p-3 text-sm">
                  <p className="font-medium">{turn.role}</p>
                  <p className="text-muted-foreground">{turn.content}</p>
                </div>
              ))}
              {session && (
                <>
                  <Textarea
                    value={message}
                    onChange={(event) => setMessage(event.target.value)}
                    placeholder="Customer message"
                  />
                  <div className="flex gap-2">
                    <Button onClick={() => void sendTurn()}>Send</Button>
                    <Button variant="outline" onClick={() => void runEval()}>
                      Evaluate
                    </Button>
                  </div>
                </>
              )}
              {evaluation && (
                <div className="rounded-md border p-3 text-sm">
                  <p>Status: {evaluation.status}</p>
                  <p>Score: {evaluation.overallScore ?? "n/a"}</p>
                  <p className="text-muted-foreground">{evaluation.summary || evaluation.errorMessage}</p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
