import { render, screen } from "@testing-library/react";
import OperationsPage from "@/app/(dashboard)/operations/page";
import OptimizationPage from "@/app/(dashboard)/optimization/page";
import LiveMonitoringPage from "@/app/(dashboard)/monitoring/page";
import AgentPerformancePage from "@/app/(dashboard)/agents/[id]/performance/page";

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
    system: [
      { name: "postgresql", status: "healthy" },
      { name: "redis", status: "healthy" },
      { name: "ai-services", status: "degraded" },
    ],
    voice: { active_calls: 2, stt_failures: 1, tts_failures: 0, llm_failures: 0, calls_last_hour: 4 },
    campaigns: { queued: 3, calling: 1, completed: 9, retrying: 1 },
    reliability: { open_circuits: 1, provider_failures: 1, recovery_events: 0 },
    ai: {},
  }),
  listCircuits: jest.fn().mockResolvedValue([
    { dependency: "llm:openai", state: "open", failureCount: 5 },
  ]),
  listProviderHealth: jest.fn().mockResolvedValue([
    {
      provider: "twilio",
      category: "telephony",
      status: "configuration_required",
      configured: false,
      failureCount: 0,
    },
  ]),
  listKnowledgeGaps: jest.fn().mockResolvedValue([
    { id: "g1", query: "warranty on Mars", reason: "unanswered", occurrenceCount: 2 },
  ]),
  listRecommendations: jest.fn().mockResolvedValue([]),
  generateRecommendations: jest.fn(),
  getAgentScore: jest.fn().mockResolvedValue({
    agentId: "agent-1",
    score: 72,
    label: "operational_performance",
    csatClaimed: false,
    weights: { completion: 0.25 },
    components: { completion: 0.8 },
    metrics: { total_calls: 10, completed_calls: 8, failed_calls: 1 },
  }),
}));

jest.mock("@/lib/api/services/campaigns", () => ({
  listLiveCalls: jest.fn().mockResolvedValue([
    {
      id: "call-1",
      campaignName: "Support Campaign",
      agentId: "agent-1",
      agentName: "Resolver",
      status: "in_progress",
      conversationState: "speaking",
      direction: "inbound",
      durationSeconds: 42,
      phoneNumber: "+15550001111",
      currentAction: "crm_lookup",
      callHealth: "degraded",
      recoveryStatus: "recovered",
      activeProviders: { stt: "deepgram", tts: "elevenlabs", llm: "openai" },
      transcript: "Customer: What is your refund policy?",
    },
  ]),
}));

describe("Phase 16 operations UI", () => {
  it("shows honest system and provider states on operations", async () => {
    render(<OperationsPage />);
    expect(await screen.findByText("Operations")).toBeInTheDocument();
    expect(await screen.findByText(/postgresql: healthy/i)).toBeInTheDocument();
    expect(screen.getByText(/ai-services: degraded/i)).toBeInTheDocument();
    expect(screen.getByText(/configuration_required/i)).toBeInTheDocument();
    expect(screen.getByText(/llm:openai/i)).toBeInTheDocument();
  });

  it("shows optimization recommendation empty state", async () => {
    render(<OptimizationPage />);
    expect(await screen.findByText("Optimization")).toBeInTheDocument();
    expect(screen.getByText(/Generate recommendations/i)).toBeInTheDocument();
    expect(
      await screen.findByText(/No recommendations yet/i)
    ).toBeInTheDocument();
  });

  it("shows monitoring provider and health fields", async () => {
    render(<LiveMonitoringPage />);
    expect(await screen.findByText(/Health degraded/i)).toBeInTheDocument();
    expect(await screen.findByText(/Providers STT deepgram/i)).toBeInTheDocument();
    expect(await screen.findByText(/Recovery recovered/i)).toBeInTheDocument();
  });

  it("shows explainable agent performance without claiming CSAT", async () => {
    render(<AgentPerformancePage />);
    expect(await screen.findByText(/Agent performance/i)).toBeInTheDocument();
    expect(await screen.findByText(/CSAT claimed: no/i)).toBeInTheDocument();
    expect(screen.getByText(/Score 72/i)).toBeInTheDocument();
  });
});
