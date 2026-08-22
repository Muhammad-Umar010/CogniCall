import { render, screen } from "@testing-library/react";
import OperationsPage from "@/app/(dashboard)/operations/page";
import AgentVersionsPage from "@/app/(dashboard)/agents/[id]/versions/page";
import KnowledgeIntelligencePage from "@/app/(dashboard)/knowledge/intelligence/page";
import CostAnalyticsPage from "@/app/(dashboard)/analytics/costs/page";
import CampaignPerformancePage from "@/app/(dashboard)/campaigns/[id]/performance/page";

jest.mock("next/navigation", () => ({
  useParams: () => ({ id: "agent-1" }),
}));

jest.mock("@/store/auth-store", () => ({
  useAuthStore: (selector: (state: { accessToken: string }) => unknown) =>
    selector({ accessToken: "token" }),
}));

jest.mock("@/lib/api/services/reliability", () => ({
  getOperationsOverview: jest.fn().mockResolvedValue({
    generatedAt: "2026-08-22T00:00:00Z",
    system: [{ name: "postgresql", status: "healthy" }],
    voice: { active_calls: 1 },
    campaigns: { queued: 0 },
    reliability: { open_circuits: 0 },
    ai: {},
    workforce: { active_agents: 2, active_campaigns: 1, active_calls: 1, completed_calls: 9 },
    quality: { average_quality: 74, resolution_rate: 0.7, accuracy: 0.8, sentiment: 0.6 },
    problems: { active_incidents: 1, knowledge_gaps: 2, tool_failures: 0 },
    optimization: { recommendations: 3, applied: 1, experiments: 0, rollbacks: 0 },
    cost: { pricing_mode: "estimated", total_cost: 2.5 },
  }),
  listCircuits: jest.fn().mockResolvedValue([]),
  listProviderHealth: jest.fn().mockResolvedValue([]),
  listKnowledgeGaps: jest.fn().mockResolvedValue([]),
}));

jest.mock("@/lib/api/services/autonomy", () => ({
  listAgentVersions: jest.fn().mockResolvedValue([
    {
      id: "v1",
      version_number: 12,
      status: "deployed",
      published_at: "2026-08-22",
      deployed_at: "2026-08-22",
      rolled_back_at: null,
      creation_reason: "manual_publish",
    },
  ]),
  deployAgentVersion: jest.fn(),
  rollbackAgentVersion: jest.fn(),
  compareAgentVersions: jest.fn(),
  listKnowledgeIntelligence: jest.fn().mockResolvedValue([
    {
      id: "g1",
      question_pattern: "refund policy",
      reason: "unanswered",
      frequency: 12,
      suggested_action: "Add a tenant-approved document",
      status: "open",
    },
  ]),
  getCostSummary: jest.fn().mockResolvedValue({
    pricing_mode: "estimated",
    total_cost: 4.2,
    cost_per_call: 0.21,
    cost_per_resolution: null,
    call_count: 20,
    by_agent: [],
    by_campaign: [],
    note: "Costs are list-price estimates, not invoiced amounts.",
  }),
  getCampaignIntelligence: jest.fn().mockResolvedValue({
    statistics: { total_calls: 8, completed_calls: 5, failed_calls: 1, no_answer_calls: 2 },
    quality: { average_quality: 66, resolution_rate: 0.5, sentiment: 0.4 },
    cost: { pricing_mode: "unavailable", total_cost: null },
    calling_windows: { "14": { total: 3, completed: 2, failed: 0 } },
    variant_performance: {},
    problems: [{ problem_type: "high_voicemail_rate", observed: 0.5 }],
  }),
}));

describe("Phase 17 operations intelligence UI", () => {
  it("shows workforce quality problems and estimated cost", async () => {
    render(<OperationsPage />);
    expect(await screen.findByText(/Active agents 2/i)).toBeInTheDocument();
    expect(screen.getByText(/Average quality 74/i)).toBeInTheDocument();
    expect(screen.getByText(/Active incidents 1/i)).toBeInTheDocument();
    expect(screen.getByText(/Cost mode estimated/i)).toBeInTheDocument();
  });

  it("shows immutable version status without edit controls for snapshots", async () => {
    render(<AgentVersionsPage />);
    expect(await screen.findByText("v12")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Deploy" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Rollback" })).toBeInTheDocument();
  });

  it("shows knowledge gaps as non-authoritative", async () => {
    render(<KnowledgeIntelligencePage />);
    expect(await screen.findByText(/refund policy/i)).toBeInTheDocument();
    expect(
      await screen.findByText(/Authoritative company knowledge: no/i)
    ).toBeInTheDocument();
  });

  it("labels cost as estimated not actual", async () => {
    render(<CostAnalyticsPage />);
    expect(await screen.findByText("Summary")).toBeInTheDocument();
    expect(screen.getByText(/list-price estimates/i)).toBeInTheDocument();
    expect(screen.getByText(/Total 4.2/i)).toBeInTheDocument();
  });

  it("shows campaign quality and detected problems", async () => {
    render(<CampaignPerformancePage />);
    expect(await screen.findByText(/Quality 66/i)).toBeInTheDocument();
    expect(await screen.findByText(/high_voicemail_rate/i)).toBeInTheDocument();
    expect(screen.getByText(/Cost \(unavailable\)/i)).toBeInTheDocument();
  });
});
