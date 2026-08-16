import { fireEvent, render, screen } from "@testing-library/react";
import { CallIntelligencePanel } from "@/components/features/calls/call-intelligence-panel";
import type { CallIntelligence } from "@/types";

const baseIntelligence: CallIntelligence = {
  callId: "call-1",
  processingStatus: "completed",
  summary: "Customer resolved a billing issue during the call.",
  shortSummary: "Billing resolved.",
  outcome: "resolved",
  outcomeConfidence: 0.9,
  outcomeReason: "Issue addressed",
  primaryIntent: "billing_question",
  intentConfidence: 0.85,
  secondaryIntents: ["account_update"],
  overallSentiment: "neutral",
  sentimentScore: 0.1,
  sentimentReason: "Polite exchange",
  topics: [{ name: "billing", referenceText: "invoice question" }],
  actionItems: [
    {
      id: "ai-1",
      description: "Send receipt",
      priority: "low",
      status: "open",
    },
  ],
  quality: {
    qualityScore: 82,
    dimensions: [{ name: "resolution", score: 85, notes: "Resolved quickly" }],
  },
  agentPerformance: {
    durationSeconds: 120,
    customerTurnCount: 3,
    agentTurnCount: 3,
    toolUsageCount: 1,
    knowledgeSearchCount: 1,
    escalationOccurred: false,
    measured: {},
    evaluated: {},
  },
  handoff: {
    requestedHuman: false,
    handoffOccurred: false,
    escalationIndicators: [],
    source: "both",
  },
  ragAnalysis: {
    knowledge_search_used: true,
    knowledge_search_count: 1,
    tool_failure_count: 0,
  },
};

describe("CallIntelligencePanel", () => {
  it("shows loading state", () => {
    render(<CallIntelligencePanel intelligence={null} loading />);
    expect(screen.getByText("Loading call intelligence...")).toBeInTheDocument();
  });

  it("shows pending/processing state", () => {
    render(
      <CallIntelligencePanel
        intelligence={{ ...baseIntelligence, processingStatus: "processing" }}
        loading={false}
      />
    );
    expect(screen.getByText("processing")).toBeInTheDocument();
    expect(
      screen.getByText(/Post-call intelligence is being generated/)
    ).toBeInTheDocument();
  });

  it("shows failed state with configuration required", () => {
    render(
      <CallIntelligencePanel
        intelligence={{
          ...baseIntelligence,
          processingStatus: "failed",
          processingError: "LLM provider not configured",
          configurationRequired: ["OPENAI_API_KEY"],
        }}
        loading={false}
      />
    );
    expect(screen.getByText("LLM provider not configured")).toBeInTheDocument();
    expect(screen.getByText(/OPENAI_API_KEY/)).toBeInTheDocument();
  });

  it("shows skipped state", () => {
    render(
      <CallIntelligencePanel
        intelligence={{
          ...baseIntelligence,
          processingStatus: "skipped",
          processingError: "No transcript available for analysis.",
        }}
        loading={false}
      />
    );
    expect(screen.getByText("No transcript available for analysis.")).toBeInTheDocument();
  });

  it("renders completed intelligence sections", () => {
    render(<CallIntelligencePanel intelligence={baseIntelligence} loading={false} />);
    expect(screen.getByText("Summary")).toBeInTheDocument();
    expect(screen.getByText("Billing resolved.")).toBeInTheDocument();
    expect(screen.getByText("Outcome & Intent")).toBeInTheDocument();
    expect(screen.getByText("resolved")).toBeInTheDocument();
    expect(screen.getByText("Primary intent:")).toBeInTheDocument();
    expect(screen.getByText("billing question")).toBeInTheDocument();
    expect(screen.getByText("Sentiment")).toBeInTheDocument();
    expect(screen.getByText("neutral")).toBeInTheDocument();
    expect(screen.getByText("Quality Evaluation")).toBeInTheDocument();
    expect(screen.getByText("82")).toBeInTheDocument();
    expect(screen.getByText("Topics")).toBeInTheDocument();
    expect(screen.getByText("billing")).toBeInTheDocument();
    expect(screen.getByText("Action Items")).toBeInTheDocument();
    expect(screen.getByText("Send receipt")).toBeInTheDocument();
    expect(screen.getByText("Agent Performance")).toBeInTheDocument();
    expect(screen.getByText("Handoff Analysis")).toBeInTheDocument();
    expect(screen.getByText("Knowledge / Tools")).toBeInTheDocument();
  });

  it("invokes reprocess action when allowed", () => {
    const onReprocess = jest.fn();
    render(
      <CallIntelligencePanel
        intelligence={baseIntelligence}
        loading={false}
        onReprocess={onReprocess}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: "Reprocess" }));
    expect(onReprocess).toHaveBeenCalledTimes(1);
  });

  it("disables reprocess while pending or reprocessing", () => {
    const onReprocess = jest.fn();
    render(
      <CallIntelligencePanel
        intelligence={{ ...baseIntelligence, processingStatus: "processing" }}
        loading={false}
        onReprocess={onReprocess}
        reprocessing
      />
    );
    expect(screen.getByRole("button", { name: "Reprocessing..." })).toBeDisabled();
  });
});
