import { render, screen } from "@testing-library/react";
import CampaignsPage from "@/app/(dashboard)/campaigns/page";
import WorkforcePage from "@/app/(dashboard)/workforce/page";
import PracticeLabPage from "@/app/(dashboard)/practice/page";

jest.mock("next/link", () => ({
  __esModule: true,
  default: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
}));

jest.mock("@/store/auth-store", () => ({
  useAuthStore: (selector: (state: { accessToken: string }) => unknown) =>
    selector({ accessToken: "token" }),
}));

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
          mode: "both",
          status: "active",
          fallbackEnabled: false,
          createdAt: "2026-08-01T00:00:00Z",
          updatedAt: "2026-08-01T00:00:00Z",
        },
      ],
      analytics: {
        autonomousResolutionRate: 80,
        autonomouslyResolved: 8,
        unresolved: 2,
        exceptionalFallback: 0,
        eligibleCompletedCalls: 10,
        campaignCount: 1,
        activeCampaignCount: 1,
        activeAgentCount: 1,
      },
      campaigns: {
        items: [
          {
            id: "camp-1",
            name: "Support Campaign",
            status: "active",
          },
        ],
      },
      agents: { items: [{ id: "a1", name: "Resolver", status: "active" }] },
      sessions: [],
    },
    loading: false,
    error: null,
    backendPending: false,
    refresh: jest.fn(),
  }),
}));

jest.mock("@/hooks/use-toast", () => ({
  toast: jest.fn(),
}));

describe("Phase 13 workforce UI", () => {
  it("renders campaigns list", () => {
    render(<CampaignsPage />);
    expect(screen.getByText("Campaigns")).toBeInTheDocument();
    expect(screen.getByText("Support Campaign")).toBeInTheDocument();
    expect(screen.getByText(/fallback disabled/i)).toBeInTheDocument();
  });

  it("renders workforce autonomous resolution rate", () => {
    render(<WorkforcePage />);
    expect(screen.getByText("AI Workforce")).toBeInTheDocument();
    expect(screen.getByText("Autonomous Resolution Rate")).toBeInTheDocument();
    expect(screen.getByText("80%")).toBeInTheDocument();
  });

  it("renders practice lab", () => {
    render(<PracticeLabPage />);
    expect(screen.getByText("Practice Lab")).toBeInTheDocument();
    expect(screen.getByText("Resolver")).toBeInTheDocument();
  });
});
