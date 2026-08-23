import { render, screen } from "@testing-library/react";
import OperationsPage from "@/app/(dashboard)/operations/page";
import OperationsWorkflowsPage from "@/app/(dashboard)/operations/workflows/page";
import OperationsWorkflowDetailPage from "@/app/(dashboard)/operations/workflows/[id]/page";

jest.mock("next/link", () => ({
  __esModule: true,
  default: ({ children, href }: { children: React.ReactNode; href: string }) => <a href={href}>{children}</a>,
}));

jest.mock("next/navigation", () => ({
  useParams: () => ({ id: "wf-1" }),
}));

jest.mock("@/store/auth-store", () => ({
  useAuthStore: (selector: (state: { accessToken: string }) => unknown) => selector({ accessToken: "token" }),
}));

jest.mock("@/lib/api/services/execution", () => {
  const workflow = {
    id: "wf-1",
    customer_request: "Move my appointment from Monday to Wednesday and send me confirmation.",
    workflow_type: "appointment_reschedule",
    status: "retrying",
    channel: "voice",
    current_step: 2,
    outcome: null,
    error_information: null,
    human_intervened: false,
    recovered: true,
    started_at: "2026-08-22T18:00:00Z",
    completed_at: null,
    created_at: "2026-08-22T18:00:00Z",
    call_id: "call-1",
    contact_id: "contact-1",
    steps: [
      {
        id: "s1",
        sequence: 1,
        step_type: "tool",
        tool_id: "appointment_lookup",
        status: "verified",
        verification_status: "verified",
        retry_count: 0,
        error_information: null,
        started_at: "2026-08-22T18:00:01Z",
        completed_at: "2026-08-22T18:00:02Z",
      },
      {
        id: "s2",
        sequence: 2,
        step_type: "tool",
        tool_id: "appointment_book",
        status: "retrying",
        verification_status: "verification_failed",
        retry_count: 1,
        error_information: "verification_failed",
        started_at: "2026-08-22T18:00:03Z",
        completed_at: null,
      },
    ],
  };
  return {
    getExecutionStatistics: jest.fn().mockResolvedValue({
      counts: { active: 2, waiting: 1, retrying: 1, completed: 8, failed: 2, cancelled: 0, total: 14 },
      autonomous_resolution_rate: 0.57,
      autonomous_execution_rate: 0.57,
      action_success_rate: 0.8,
      recovery_rate: 0.5,
      human_dependency_rate: 0,
      average_duration_seconds: 12,
      average_steps: 4,
      average_retries: 0.2,
      common_failures: [{ reason: "configuration_required", count: 2 }],
    }),
    listExecutionWorkflows: jest.fn().mockResolvedValue({ items: [workflow], total: 1 }),
    getExecutionWorkflow: jest.fn().mockResolvedValue(workflow),
  };
});

jest.mock("@/lib/api/services/reliability", () => ({
  getOperationsOverview: jest.fn().mockResolvedValue({
    generatedAt: "2026-08-22T00:00:00Z",
    system: [{ name: "postgresql", status: "healthy" }],
    voice: {},
    campaigns: {},
    reliability: {},
  }),
  listCircuits: jest.fn().mockResolvedValue([]),
  listProviderHealth: jest.fn().mockResolvedValue([]),
  listKnowledgeGaps: jest.fn().mockResolvedValue([]),
}));

jest.mock("@/lib/api/services/customers", () => ({
  getCustomerStatistics: jest.fn().mockResolvedValue({
    customers: 4,
    lifecycle_counts: { interested: 2, converted: 1, new: 1 },
    journey_counts: { active: 1, waiting: 1, completed: 2 },
    followup_counts: { scheduled: 1, completed: 1 },
    blocked_communications: 1,
    opted_out_customers: 0,
    journey_completion_rate: 0.5,
    followup_success_rate: 0.5,
    unresolved_customer_rate: 0.5,
    lifecycle_conversion_rate: 0.25,
    active_journeys: [{ id: "j1" }],
    upcoming_followups: [{ id: "f1" }],
  }),
}));

describe("Phase 19 operations workflows UI", () => {
  it("shows workflow analytics on operations", async () => {
    render(<OperationsPage />);
    expect(await screen.findByText("Autonomous execution")).toBeInTheDocument();
    expect(screen.getByText(/Autonomous resolution rate/i)).toBeInTheDocument();
    expect(screen.getByText(/Human dependency rate/i)).toBeInTheDocument();
    expect(screen.getByText("View workflows")).toBeInTheDocument();
    expect(screen.getByText("Customer journeys")).toBeInTheDocument();
    expect(screen.getByText(/Blocked communications 1/i)).toBeInTheDocument();
    expect(screen.getByText(/Journey completion 50%/i)).toBeInTheDocument();
  });

  it("renders workflow list states and source", async () => {
    render(<OperationsWorkflowsPage />);
    expect(await screen.findByText("appointment_reschedule")).toBeInTheDocument();
    expect(screen.getByText("retrying")).toBeInTheDocument();
    expect(screen.getByText(/Source voice/i)).toBeInTheDocument();
  });

  it("renders execution timeline and failed retry state", async () => {
    render(<OperationsWorkflowDetailPage />);
    expect(await screen.findByText("Customer request")).toBeInTheDocument();
    expect(screen.getByText(/Move my appointment from Monday to Wednesday/i)).toBeInTheDocument();
    expect(screen.getByText(/Step 1 ✓ appointment_lookup/i)).toBeInTheDocument();
    expect(screen.getByText(/Step 2 ⟳ appointment_book/i)).toBeInTheDocument();
    expect(screen.getByText(/verification verification_failed/i)).toBeInTheDocument();
    expect(screen.getByText("recovered")).toBeInTheDocument();
  });
});
