"use client";

import { useCallback, useState } from "react";
import { useParams } from "next/navigation";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useAuthStore } from "@/store/auth-store";
import { toast } from "@/hooks/use-toast";
import {
  compareAgentVersions,
  deployAgentVersion,
  listAgentVersions,
  rollbackAgentVersion,
} from "@/lib/api/services/autonomy";

export default function AgentVersionsPage() {
  const params = useParams();
  const id = params.id as string;
  const accessToken = useAuthStore((s) => s.accessToken);
  const fetchVersions = useCallback((token: string) => listAgentVersions(token, id), [id]);
  const { data, loading, error, refresh } = useAsyncQuery(fetchVersions);
  const [compare, setCompare] = useState<Record<string, unknown> | null>(null);

  return (
    <div>
      <PageHeader
        title="Agent versions"
        description="Immutable published snapshots. Deployed versions cannot be edited in place."
      />
      {loading && <LoadingState message="Loading versions..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      <div className="grid gap-4">
        {(data ?? []).map((row) => (
          <Card key={String(row.id)}>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>v{String(row.version_number)}</CardTitle>
              <Badge>{String(row.status ?? "published")}</Badge>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              <p>Created {String(row.published_at ?? "unknown")}</p>
              <p>Deployed {String(row.deployed_at ?? "never")}</p>
              <p>Rolled back {String(row.rolled_back_at ?? "no")}</p>
              <p>Reason {String(row.creation_reason ?? "manual_publish")}</p>
              {accessToken && String(row.status) !== "rolled_back" && (
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={async () => {
                      await deployAgentVersion(accessToken, id, String(row.id));
                      toast({ title: "Version deployed" });
                      await refresh();
                    }}
                  >
                    Deploy
                  </Button>
                  {String(row.status) === "deployed" && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={async () => {
                        await rollbackAgentVersion(accessToken, id, String(row.id));
                        toast({ title: "Rolled back to previous stable version" });
                        await refresh();
                      }}
                    >
                      Rollback
                    </Button>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
      {accessToken && (data?.length ?? 0) >= 2 && (
        <Button
          className="mt-4"
          variant="outline"
          onClick={async () => {
            const left = String(data![1].id);
            const right = String(data![0].id);
            setCompare(await compareAgentVersions(accessToken, id, left, right));
          }}
        >
          Compare latest two versions
        </Button>
      )}
      {compare && (
        <Card className="mt-4">
          <CardHeader>
            <CardTitle>Comparison</CardTitle>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            <pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(compare, null, 2)}</pre>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
