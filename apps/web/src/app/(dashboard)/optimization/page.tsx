"use client";

import { useState } from "react";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useAuthStore } from "@/store/auth-store";
import { toast } from "@/hooks/use-toast";
import { listRecommendations } from "@/lib/api/services/reliability";
import {
  applyRecommendation,
  listExperiments,
  rollbackRecommendation,
  runOptimizationCycle,
} from "@/lib/api/services/autonomy";

export default function OptimizationPage() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const [generating, setGenerating] = useState(false);
  const { data, loading, error, refresh } = useAsyncQuery(listRecommendations);
  const experimentsQuery = useAsyncQuery(listExperiments);

  return (
    <div>
      <PageHeader
        title="Optimization"
        description="Controlled recommendations with safety classification, evidence, and rollback. Autonomous apply only happens inside SAFE bounds."
        action={
          <Button
            disabled={!accessToken || generating}
            onClick={async () => {
              if (!accessToken) return;
              setGenerating(true);
              try {
                await runOptimizationCycle(accessToken);
                toast({ title: "Optimization cycle completed from real metrics" });
                await refresh();
                await experimentsQuery.refresh();
              } catch (err) {
                toast({
                  title: "Could not run optimization cycle",
                  description: err instanceof Error ? err.message : "Try again",
                  variant: "destructive",
                });
              } finally {
                setGenerating(false);
              }
            }}
          >
            Run optimization cycle
          </Button>
        }
      />
      {loading && <LoadingState message="Loading recommendations..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {!loading && !error && (data?.length ?? 0) === 0 && (
        <p className="text-sm text-muted-foreground">
          No recommendations yet. Generate after campaigns have real call volume.
        </p>
      )}
      <div className="grid gap-4">
        {(data ?? []).map((item) => (
          <Card key={item.id}>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-lg">{item.category}</CardTitle>
              <div className="flex gap-2">
                {item.safetyClass && <Badge variant="outline">{item.safetyClass}</Badge>}
                <Badge>{item.status}</Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              <p className="text-foreground">{item.recommendation}</p>
              {item.expectedImpact && <p>Expected impact: {item.expectedImpact}</p>}
              <p>
                Confidence {Math.round(item.confidence * 100)}%
                {item.autoApplied ? " · auto-applied within policy" : " · requires review"}
              </p>
              {item.proposedChange && (
                <p>Proposed: {JSON.stringify(item.proposedChange)}</p>
              )}
              {item.currentConfiguration && (
                <p>Current: {JSON.stringify(item.currentConfiguration)}</p>
              )}
              {item.evidence && <p>Evidence: {JSON.stringify(item.evidence)}</p>}
              {item.rejectedReason && <p>Rejected: {item.rejectedReason}</p>}
              {accessToken && item.status !== "applied" && item.status !== "rolled_back" && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={async () => {
                    try {
                      await applyRecommendation(accessToken, item.id);
                      toast({ title: "Recommendation applied via versioned deploy" });
                      await refresh();
                    } catch (err) {
                      toast({
                        title: "Apply blocked",
                        description: err instanceof Error ? err.message : "Safety check rejected the change",
                        variant: "destructive",
                      });
                    }
                  }}
                >
                  Validate & apply
                </Button>
              )}
              {accessToken && item.status === "applied" && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={async () => {
                    try {
                      await rollbackRecommendation(accessToken, item.id);
                      toast({ title: "Rolled back to previous stable version" });
                      await refresh();
                    } catch (err) {
                      toast({
                        title: "Rollback unavailable",
                        description: err instanceof Error ? err.message : "No rollback version recorded",
                        variant: "destructive",
                      });
                    }
                  }}
                >
                  Rollback
                </Button>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
      <Card className="mt-6">
        <CardHeader>
          <CardTitle>Experiments</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-sm text-muted-foreground">
          {(experimentsQuery.data?.length ?? 0) === 0 && (
            <p>No controlled experiments yet. Winners are not declared until sample size is sufficient.</p>
          )}
          {(experimentsQuery.data ?? []).map((row) => (
            <p key={String(row.id)}>
              {String(row.status)} · sample {String(row.sample_size ?? 0)} · winner{" "}
              {String(row.winner ?? "undecided")}
            </p>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
