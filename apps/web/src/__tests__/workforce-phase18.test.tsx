import { render, screen } from "@testing-library/react";
import WorkforcePage from "@/app/(dashboard)/workforce/page";
import WorkforceNetworkPage from "@/app/(dashboard)/workforce/network/page";
import WorkforceDetailPage from "@/app/(dashboard)/workforce/[id]/page";
import CallDetailPage from "@/app/(dashboard)/calls/[id]/page";

jest.mock("next/link", () => ({
  __esModule: true,
  default: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
}));

jest.mock("next/navigation", () => ({
  useParams: () => ({ id: "wf-1" }),
}));

jest.mock("@/store/auth-store", () => ({
  useAuthStore: (selector: (state: { accessToken: string; tenant: { id: string } }) => unknown) =>
    selector({ accessToken: "token", tenant: { id: "tenant-1" } }),
}));

jest.mock("@/hooks/use-call-events", () => ({
  useCallEvents: () => ({ isConnected: false }),
}));

const dashboard = {
  health: { healthy: 2, degraded: 1, unavailable: 0 },
  workload: { active_calls: 3, queued_calls: 1, utilization: 40 },
  routing: { volume: 12, success: 11, handoffs: 4 },
  performance: { quality: 81, resolution: 0.7, sentiment: 0.4 },
  cost: { cost_per_call: 0.42, cost_per_resolution: 0.6 },
  agents: [
    {
      workforce_id: "wf-1",
      agent_id: "a-support",
      name: "Support Agent",
      capabilities: ["support"],
      status: "healthy",
      utilization: 20,
      active_calls: 1,
    },
    {
      workforce_id: "wf-1",
      agent_id: "a-billing",
      name: "Billing Agent",
      capabilities: ["billing"],
      status: "healthy",
      utilization: 10,
      active_calls: 0,
    },
  ],
  network: [{ from: "support", to: "billing", workflow: "Complaint" }],
};

jest.mock("@/hooks/use-async-query", () => ({
  useAsyncQuery: () => ({
    data: {
      analytics: {
        autonomousResolutionRate: 80,
        autonomouslyResolved: 8,
        unresolved: 2,
        exceptionalFallback: 0,
        eligibleCompletedCalls: 10,
      },
      campaigns: { items: [{ id: "camp-1", name: "Support Campaign", status: "active" }] },
      dashboard,
      workforces: { items: [{ id: "wf-1", name: "Primary" }], total: 1 },
      agents: [
        {
          agent_id: "a-support",
          agent_name: "Support Agent",
          capabilities: ["support"],
          active_calls: 1,
          availability: "available",
        },
      ],
      decisions: [
        { id: "d1", intent: "billing", routing_reason: "explicit_rule", outcome: "selected" },
      ],
      workflows: [{ id: "w1", name: "Complaint", status: "published", current_version: 1 }],
      analyticsDetail: { routing_analytics: { routing_volume: 12, handoff_count: 4 } },
      call: {
        id: "wf-1",
        agentId: "a-support",
        direction: "inbound",
        status: "completed",
        createdAt: "2026-08-22T10:31:00Z",
      },
      transcript: { segments: [] },
      recording: null,
      intelligence: null,
      crm: null,
      events: [
        {
          id: "e1",
          eventType: "workforce.call.routed",
          createdAt: "2026-08-22T10:31:00Z",
          payload: { intent: "support" },
        },
        {
          id: "e2",
          eventType: "agent.handoff.completed",
          createdAt: "2026-08-22T10:33:00Z",
          payload: { destination_agent_id: "a-billing", intent: "billing" },
        },
      ],
      handoffs: [{ id: "h1", status: "completed", reason: "billing" }],
    },
    loading: false,
    error: null,
    refresh: jest.fn(),
  }),
}));

describe("Phase 18 workforce UI", () => {
  it("renders workforce health, routing, and cost", () => {
    render(<WorkforcePage />);
    expect(screen.getByText("Workforce Health")).toBeInTheDocument();
    expect(screen.getByText("Healthy agents")).toBeInTheDocument();
    expect(screen.getByText("Routing volume")).toBeInTheDocument();
    expect(screen.getByText("Handoffs")).toBeInTheDocument();
    expect(screen.getByText("Cost per call")).toBeInTheDocument();
    expect(screen.getByText("Autonomous Resolution Rate")).toBeInTheDocument();
  });

  it("renders agent network relationships", () => {
    render(<WorkforceNetworkPage />);
    expect(screen.getByText("Agent network")).toBeInTheDocument();
    expect(screen.getByText("Support Agent")).toBeInTheDocument();
    expect(screen.getByText(/support → billing/i)).toBeInTheDocument();
    expect(screen.getByText("Complaint")).toBeInTheDocument();
  });

  it("renders routing and workflow management", () => {
    render(<WorkforceDetailPage />);
    expect(screen.getByText("Routing decisions")).toBeInTheDocument();
    expect(screen.getByText("explicit_rule")).toBeInTheDocument();
    expect(screen.getByText("Complaint")).toBeInTheDocument();
  });

  it("renders handoff timeline on call detail", () => {
    render(<CallDetailPage />);
    expect(screen.getByText("Agent handoff timeline")).toBeInTheDocument();
    expect(screen.getAllByText("agent.handoff.completed").length).toBeGreaterThan(0);
    expect(screen.getByText("Context transferred")).toBeInTheDocument();
  });
});
