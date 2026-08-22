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
import {
  generateRecommendations,
  listRecommendations,
} from "@/lib/api/services/reliability";

export default function OptimizationPage() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const [generating, setGenerating] = useState(false);
  const { data, loading, error, refresh } = useAsyncQuery(listRecommendations);

  return (
    <div>
      <PageHeader
        title="Optimization"
        description="Controlled recommendations from real campaign and agent metrics. Automatic changes stay inside configured safety bounds."
        action={
          <Button
            disabled={!accessToken || generating}
            onClick={async () => {
              if (!accessToken) return;
              setGenerating(true);
              try {
                await generateRecommendations(accessToken);
                toast({ title: "Recommendations generated from current metrics" });
                await refresh();
              } catch (err) {
                toast({
                  title: "Could not generate recommendations",
                  description: err instanceof Error ? err.message : "Try again",
                  variant: "destructive",
                });
              } finally {
                setGenerating(false);
              }
            }}
          >
            Generate recommendations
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
              <Badge>{item.status}</Badge>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              <p className="text-foreground">{item.recommendation}</p>
              {item.expectedImpact && <p>Expected impact: {item.expectedImpact}</p>}
              <p>
                Confidence {Math.round(item.confidence * 100)}%
                {item.autoApplied ? " · auto-applied within policy" : " · requires review"}
              </p>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
