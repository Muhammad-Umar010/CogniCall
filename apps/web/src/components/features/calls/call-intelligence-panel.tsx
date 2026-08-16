"use client";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { LoadingState } from "@/components/shared/status-states";
import type { CallIntelligence } from "@/types";

interface CallIntelligencePanelProps {
  intelligence: CallIntelligence | null;
  loading: boolean;
  onReprocess?: () => void;
  reprocessing?: boolean;
}

function StatusBadge({ status }: { status: CallIntelligence["processingStatus"] }) {
  const variant =
    status === "completed"
      ? "default"
      : status === "failed" || status === "skipped"
        ? "destructive"
        : "secondary";
  return <Badge variant={variant}>{status.replace(/_/g, " ")}</Badge>;
}

function formatLabel(value: string): string {
  return value.replace(/_/g, " ");
}

export function CallIntelligencePanel({
  intelligence,
  loading,
  onReprocess,
  reprocessing,
}: CallIntelligencePanelProps) {
  if (loading) {
    return <LoadingState message="Loading call intelligence..." />;
  }

  if (!intelligence) {
    return (
      <Card>
        <CardContent className="pt-6 text-sm text-muted-foreground">
          Intelligence data is not available yet.
        </CardContent>
      </Card>
    );
  }

  const isPending = intelligence.processingStatus === "pending" || intelligence.processingStatus === "processing";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge status={intelligence.processingStatus} />
        {onReprocess && (
          <Button
            variant="outline"
            size="sm"
            onClick={onReprocess}
            disabled={reprocessing || isPending}
          >
            {reprocessing ? "Reprocessing..." : "Reprocess"}
          </Button>
        )}
      </div>

      {isPending && (
        <Card>
          <CardContent className="pt-6 text-sm text-muted-foreground">
            Post-call intelligence is being generated. This page will update automatically.
          </CardContent>
        </Card>
      )}

      {intelligence.processingStatus === "failed" && (
        <Card className="border-destructive/30">
          <CardContent className="pt-6 text-sm text-destructive">
            {intelligence.processingError ?? "Intelligence processing failed."}
            {intelligence.configurationRequired?.length ? (
              <p className="mt-2 text-muted-foreground">
                Configuration required: {intelligence.configurationRequired.join(", ")}
              </p>
            ) : null}
          </CardContent>
        </Card>
      )}

      {intelligence.processingStatus === "skipped" && (
        <Card>
          <CardContent className="pt-6 text-sm text-muted-foreground">
            {intelligence.processingError ?? "No transcript available for analysis."}
          </CardContent>
        </Card>
      )}

      {intelligence.processingStatus === "completed" && (
        <>
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Summary</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                {intelligence.shortSummary && (
                  <p className="font-medium">{intelligence.shortSummary}</p>
                )}
                {intelligence.summary && (
                  <p className="text-muted-foreground">{intelligence.summary}</p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Outcome & Intent</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                {intelligence.outcome && (
                  <div>
                    <span className="font-medium">Outcome: </span>
                    <Badge variant="outline">{formatLabel(intelligence.outcome)}</Badge>
                    {intelligence.outcomeConfidence != null && (
                      <span className="ml-2 text-muted-foreground">
                        ({Math.round(intelligence.outcomeConfidence * 100)}% confidence)
                      </span>
                    )}
                  </div>
                )}
                {intelligence.outcomeReason && (
                  <p className="text-muted-foreground">{intelligence.outcomeReason}</p>
                )}
                {intelligence.primaryIntent && (
                  <div>
                    <span className="font-medium">Primary intent: </span>
                    {formatLabel(intelligence.primaryIntent)}
                  </div>
                )}
                {intelligence.secondaryIntents?.length ? (
                  <div className="flex flex-wrap gap-1">
                    {intelligence.secondaryIntents.map((intent) => (
                      <Badge key={intent} variant="secondary">
                        {formatLabel(intent)}
                      </Badge>
                    ))}
                  </div>
                ) : null}
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Sentiment</CardTitle>
              </CardHeader>
              <CardContent className="text-sm">
                {intelligence.overallSentiment ? (
                  <div className="space-y-2">
                    <Badge>{formatLabel(intelligence.overallSentiment)}</Badge>
                    {intelligence.sentimentScore != null && (
                      <p className="text-muted-foreground">
                        Score: {intelligence.sentimentScore.toFixed(2)} (-1 negative to +1 positive)
                      </p>
                    )}
                    {intelligence.sentimentReason && (
                      <p className="text-muted-foreground">{intelligence.sentimentReason}</p>
                    )}
                  </div>
                ) : (
                  <p className="text-muted-foreground">No sentiment analysis available.</p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Quality Evaluation</CardTitle>
              </CardHeader>
              <CardContent className="text-sm">
                {intelligence.quality?.qualityScore != null ? (
                  <div className="space-y-3">
                    <p className="text-2xl font-bold">{Math.round(intelligence.quality.qualityScore)}</p>
                    {intelligence.quality.dimensions.map((dim) => (
                      <div key={dim.name}>
                        <span className="font-medium capitalize">{formatLabel(dim.name)}</span>
                        {dim.score != null && (
                          <span className="ml-2 text-muted-foreground">{Math.round(dim.score)}/100</span>
                        )}
                        {dim.notes && <p className="text-muted-foreground">{dim.notes}</p>}
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-muted-foreground">No quality evaluation available.</p>
                )}
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Topics</CardTitle>
              </CardHeader>
              <CardContent>
                {intelligence.topics.length ? (
                  <ul className="space-y-2 text-sm">
                    {intelligence.topics.map((topic) => (
                      <li key={topic.name}>
                        <span className="font-medium">{topic.name}</span>
                        {topic.referenceText && (
                          <p className="text-muted-foreground">&ldquo;{topic.referenceText}&rdquo;</p>
                        )}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-muted-foreground">No topics identified.</p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Action Items</CardTitle>
              </CardHeader>
              <CardContent>
                {intelligence.actionItems.length ? (
                  <ul className="space-y-2 text-sm">
                    {intelligence.actionItems.map((item) => (
                      <li key={item.id} className="flex items-start justify-between gap-2">
                        <span>{item.description}</span>
                        <div className="flex gap-1">
                          {item.priority && <Badge variant="outline">{item.priority}</Badge>}
                          <Badge variant="secondary">{item.status}</Badge>
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-muted-foreground">No action items identified.</p>
                )}
              </CardContent>
            </Card>
          </div>

          {(intelligence.agentPerformance || intelligence.handoff || intelligence.ragAnalysis) && (
            <div className="grid gap-6 lg:grid-cols-3">
              {intelligence.agentPerformance && (
                <Card>
                  <CardHeader>
                    <CardTitle>Agent Performance</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-1 text-sm">
                    {intelligence.agentPerformance.durationSeconds != null && (
                      <p>Duration: {intelligence.agentPerformance.durationSeconds}s</p>
                    )}
                    {intelligence.agentPerformance.customerTurnCount != null && (
                      <p>Customer turns: {intelligence.agentPerformance.customerTurnCount}</p>
                    )}
                    {intelligence.agentPerformance.agentTurnCount != null && (
                      <p>Agent turns: {intelligence.agentPerformance.agentTurnCount}</p>
                    )}
                    {intelligence.agentPerformance.toolUsageCount != null && (
                      <p>Tool usage: {intelligence.agentPerformance.toolUsageCount}</p>
                    )}
                    {intelligence.agentPerformance.knowledgeSearchCount != null && (
                      <p>Knowledge searches: {intelligence.agentPerformance.knowledgeSearchCount}</p>
                    )}
                  </CardContent>
                </Card>
              )}

              {intelligence.handoff && (
                <Card>
                  <CardHeader>
                    <CardTitle>Handoff Analysis</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-1 text-sm">
                    <p>
                      Human requested:{" "}
                      {intelligence.handoff.requestedHuman == null
                        ? "unknown"
                        : intelligence.handoff.requestedHuman
                          ? "yes"
                          : "no"}
                    </p>
                    <p>Handoff occurred: {intelligence.handoff.handoffOccurred ? "yes" : "no"}</p>
                    {intelligence.handoff.escalationIndicators.length > 0 && (
                      <ul className="mt-2 list-disc pl-4 text-muted-foreground">
                        {intelligence.handoff.escalationIndicators.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    )}
                  </CardContent>
                </Card>
              )}

              {intelligence.ragAnalysis && (
                <Card>
                  <CardHeader>
                    <CardTitle>Knowledge / Tools</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-1 text-sm">
                    <p>
                      Knowledge search used:{" "}
                      {intelligence.ragAnalysis.knowledge_search_used ? "yes" : "no"}
                    </p>
                    {intelligence.ragAnalysis.knowledge_search_count != null && (
                      <p>Searches: {String(intelligence.ragAnalysis.knowledge_search_count)}</p>
                    )}
                    {intelligence.ragAnalysis.tool_failure_count != null && (
                      <p>Tool failures: {String(intelligence.ragAnalysis.tool_failure_count)}</p>
                    )}
                  </CardContent>
                </Card>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
