import { render, screen } from "@testing-library/react";
import CustomersPage from "@/app/(dashboard)/customers/page";
import Customer360Page from "@/app/(dashboard)/customers/[id]/page";

jest.mock("next/link", () => ({
  __esModule: true,
  default: ({ children, href }: { children: React.ReactNode; href: string }) => <a href={href}>{children}</a>,
}));

jest.mock("next/navigation", () => ({
  useParams: () => ({ id: "cust-1" }),
}));

jest.mock("@/store/auth-store", () => ({
  useAuthStore: (selector: (state: { accessToken: string }) => unknown) => selector({ accessToken: "token" }),
}));

jest.mock("@/lib/api/services/customers", () => ({
  listCustomers: jest.fn().mockResolvedValue({
    items: [
      {
        id: "cust-1",
        phone_number: "+15555550100",
        email: null,
        display_name: "Ada",
        lifecycle_state: "interested",
      },
    ],
    total: 1,
    page: 1,
    page_size: 20,
  }),
  getCustomerContext: jest.fn().mockResolvedValue({
    customer: {
      id: "cust-1",
      phone_number: "+15555550100",
      email: null,
      display_name: "Ada",
      lifecycle_state: "interested",
    },
    lifecycle: { state: "interested", source: "human", confidence: null, reason: "asked about pricing" },
    preferences: {
      preferred_channel: "sms",
      opted_out: false,
      do_not_contact: false,
      sms_enabled: true,
      email_enabled: true,
      voice_enabled: true,
      quiet_hours_start: null,
      quiet_hours_end: null,
      frequency_limit_per_day: 3,
    },
    memories: [
      { id: "m1", key: "preferred_time", value: "Wednesday afternoon", source_kind: "verified_fact", is_verified: true },
    ],
    journeys: [
      {
        id: "j1",
        journey_type: "lead_nurture",
        current_objective: "qualify lead",
        current_step: 1,
        next_action: "wait",
        status: "waiting",
        scheduled_at: "2026-08-23T12:00:00Z",
        error_information: null,
        steps: [{ sequence: 1, step_type: "wait", tool_id: null, status: "waiting", error_information: null }],
      },
    ],
    calls: [{ id: "call-1", status: "completed", direction: "inbound", created_at: "2026-08-16T11:00:00Z" }],
    contacts: [{ id: "c1", campaign_id: "camp-1", name: "Ada", status: "active", last_outcome: null }],
    followups: [
      {
        id: "f1",
        objective: "check in",
        channel: "sms",
        status: "scheduled",
        scheduled_at: "2026-08-24T12:00:00Z",
        block_reason: null,
      },
    ],
    calls: [],
    timeline: [
      {
        id: "t1",
        event_type: "customer.created",
        channel: null,
        outcome: null,
        source: "system",
        created_at: "2026-08-23T11:00:00Z",
      },
    ],
    unresolved_objectives: ["qualify lead"],
    next_action: { action: "continue_objective", when: "now", reason: "qualify lead" },
  }),
}));

describe("Phase 20 customer 360 UI", () => {
  it("lists customers with lifecycle", async () => {
    render(<CustomersPage />);
    expect(await screen.findByText("Ada")).toBeInTheDocument();
    expect(screen.getByText("interested")).toBeInTheDocument();
    expect(screen.getByText("+15555550100")).toBeInTheDocument();
  });

  it("renders 360 lifecycle, memory, journey, follow-up, and timeline", async () => {
    render(<Customer360Page />);
    expect(await screen.findByText("Ada")).toBeInTheDocument();
    expect(screen.getByText("Memory")).toBeInTheDocument();
    expect(screen.getByText(/Wednesday afternoon/)).toBeInTheDocument();
    expect(screen.getByText(/lead_nurture/)).toBeInTheDocument();
    expect(screen.getByText(/Step 1 wait waiting/)).toBeInTheDocument();
    expect(screen.getByText(/check in/)).toBeInTheDocument();
    expect(screen.getByText(/customer.created/)).toBeInTheDocument();
    expect(screen.getAllByText(/qualify lead/).length).toBeGreaterThan(0);
    expect(screen.getByText("Calls")).toBeInTheDocument();
    expect(screen.getByText("CRM")).toBeInTheDocument();
  });
});
