"use client";

import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { listKnowledgeIntelligence } from "@/lib/api/services/autonomy";

export default function KnowledgeIntelligencePage() {
  const { data, loading, error, refresh } = useAsyncQuery(listKnowledgeIntelligence);

  return (
    <div>
      <PageHeader
        title="Knowledge intelligence"
        description="Repeated unanswered questions and suggested reviews. Generated facts are never treated as company policy."
      />
      {loading && <LoadingState message="Loading knowledge intelligence..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {!loading && !error && (data?.length ?? 0) === 0 && (
        <p className="text-sm text-muted-foreground">No knowledge gaps recorded.</p>
      )}
      <div className="grid gap-4">
        {(data ?? []).map((row) => (
          <Card key={String(row.id)}>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-lg">{String(row.question_pattern || row.query)}</CardTitle>
              <Badge variant="outline">{String(row.status ?? "open")}</Badge>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-muted-foreground">
              <p>Reason: {String(row.reason)}</p>
              <p>Frequency: {String(row.frequency ?? 0)}</p>
              <p>Suggested action: {String(row.suggested_action ?? "Review with a human editor")}</p>
              <p>Authoritative company knowledge: no — this is an evidence-based gap, not a generated policy.</p>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
