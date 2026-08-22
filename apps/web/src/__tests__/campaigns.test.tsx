import { fireEvent, render, screen } from "@testing-library/react";
import CampaignsPage from "@/app/(dashboard)/campaigns/page";
import CampaignDetailPage from "@/app/(dashboard)/campaigns/[id]/page";
import LiveMonitoringPage from "@/app/(dashboard)/monitoring/page";

jest.mock("next/link", () => ({
  __esModule: true,
  default: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
}));

jest.mock("next/navigation", () => ({
  useParams: () => ({ id: "camp-1" }),
}));

jest.mock("@/store/auth-store", () => ({
  useAuthStore: (selector: (state: { accessToken: string }) => unknown) =>
    selector({ accessToken: "token" }),
}));

const refresh = jest.fn();

jest.mock("@/hooks/use-async-query", () => ({
  useAsyncQuery: () => ({
    data: {
      items: [
        {
          id: "camp-1",
          name: "Support Campaign",
          description: "Resolve billing issues",
          language: "en",
          timezone: "UTC",
          mode: "blended",
          campaignType: "blended",
          status: "running",
          fallbackEnabled: false,
          createdAt: "2026-08-01T00:00:00Z",
          updatedAt: "2026-08-01T00:00:00Z",
        },
      ],
      campaign: {
        id: "camp-1",
        name: "Support Campaign",
        language: "en",
        timezone: "UTC",
        mode: "blended",
        campaignType: "blended",
        status: "running",
        fallbackEnabled: false,
        createdAt: "2026-08-01T00:00:00Z",
        updatedAt: "2026-08-01T00:00:00Z",
      },
      analytics: {
        autonomousResolutionRate: 80,
        autonomouslyResolved: 8,
        unresolved: 2,
        exceptionalFallback: 0,
        eligibleCompletedCalls: 10,
        contactCount: 4,
        knowledgeDocumentCount: 1,
        answerRate: 70,
        activeCalls: 1,
      },
      contacts: { items: [{ id: "c1", name: "Ada", phoneNumber: "+15551234567", status: "queued" }] },
      knowledge: [],
      agents: { items: [{ id: "a1", name: "Resolver", status: "deployed" }] },
      tools: [{ toolId: "knowledge_search", name: "Knowledge search", description: "RAG", enabled: true }],
      agentId: "a1",
      live: { activeCalls: 1, queuedContacts: 3, status: "running" },
    },
    loading: false,
    error: null,
    backendPending: false,
    refresh,
  }),
}));

jest.mock("@/hooks/use-toast", () => ({
  toast: jest.fn(),
}));

const startMock = jest.fn().mockResolvedValue({});

jest.mock("@/lib/api/services/campaigns", () => ({
  createCampaign: jest.fn(),
  listCampaigns: jest.fn(),
  setCampaignStatus: (...args: unknown[]) => startMock(...args),
  scheduleCampaign: jest.fn().mockResolvedValue({}),
  createCampaignContact: jest.fn().mockResolvedValue({}),
  importCampaignContacts: jest.fn().mockResolvedValue({ created: 1, duplicates: 0, invalid: 0 }),
  assignCampaignAgent: jest.fn(),
  assignCampaignKnowledge: jest.fn(),
  getCampaign: jest.fn(),
  getCampaignAnalytics: jest.fn(),
  getCampaignLive: jest.fn(),
  listAgentTools: jest.fn(),
  listCampaignContacts: jest.fn(),
  listCampaignKnowledge: jest.fn(),
  listLiveCalls: jest.fn().mockResolvedValue([]),
  updateCampaign: jest.fn(),
  setAgentTool: jest.fn(),
}));

jest.mock("@/lib/api/services/agents", () => ({
  listAgents: jest.fn(),
}));

jest.mock("@/lib/api/services/documents", () => ({
  listDocuments: jest.fn().mockResolvedValue([]),
}));

describe("Phase 14 campaign operations UI", () => {
  it("renders campaigns list with running status", () => {
    render(<CampaignsPage />);
    expect(screen.getByText("Campaigns")).toBeInTheDocument();
    expect(screen.getByText("Support Campaign")).toBeInTheDocument();
    expect(screen.getByText(/fallback disabled/i)).toBeInTheDocument();
  });

  it("renders campaign detail controls", () => {
    render(<CampaignDetailPage />);
    expect(screen.getByRole("button", { name: "Start" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Pause" })).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Resume" })).toBeInTheDocument();
      expect(screen.getByText("running")).toBeInTheDocument();
  });

  it("starts a campaign from detail", () => {
    render(<CampaignDetailPage />);
    fireEvent.click(screen.getByRole("button", { name: "Start" }));
    expect(startMock).toHaveBeenCalled();
  });
});

describe("Live monitoring", () => {
  it("renders the monitoring page", () => {
    render(<LiveMonitoringPage />);
    expect(screen.getByText("Live Monitoring")).toBeInTheDocument();
  });
});
