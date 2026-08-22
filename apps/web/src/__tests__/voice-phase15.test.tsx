import { render, screen } from "@testing-library/react";
import LiveMonitoringPage from "@/app/(dashboard)/monitoring/page";
import { AgentForm } from "@/components/features/agents/agent-form";
import CallDetailPage from "@/app/(dashboard)/calls/[id]/page";

jest.mock("next/navigation", () => ({
  useParams: () => ({ id: "call-test-id" }),
}));

jest.mock("@/store/auth-store", () => ({
  useAuthStore: (selector: (state: { accessToken: string; tenant: { id: string } }) => unknown) =>
    selector({ accessToken: "token", tenant: { id: "tenant-1" } }),
}));

jest.mock("@/hooks/use-call-events", () => ({
  useCallEvents: () => ({ isConnected: true }),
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
      transcript: "Customer: What is your refund policy?\nAI: Our refund window is 30 days.",
    },
  ]),
}));

jest.mock("@/lib/api/services/calls", () => ({
  getCall: jest.fn().mockResolvedValue({
    id: "call-test-id",
    agentId: "agent-1",
    direction: "inbound",
    status: "completed",
    phoneNumber: "+15551234567",
    durationSeconds: 90,
    disposition: "INFORMATION_PROVIDED",
    conversationState: "completed",
    createdAt: "2026-01-01T00:00:00Z",
  }),
  getCallTranscript: jest.fn().mockResolvedValue({
    transcript: "caller: Hello\nassistant: Hi there",
    segments: [
      { speaker: "caller", text: "Hello", sequence: 0 },
      { speaker: "assistant", text: "Hi there", sequence: 1 },
    ],
  }),
  getCallRecording: jest.fn().mockResolvedValue({ message: "No recording available" }),
  getCallEvents: jest.fn().mockResolvedValue([
    { id: "e1", eventType: "call.tool.started", payload: { name: "knowledge_search" }, createdAt: "2026-01-01T00:00:01Z" },
    { id: "e2", eventType: "call.dispositioned", payload: { disposition: "INFORMATION_PROVIDED" }, createdAt: "2026-01-01T00:01:00Z" },
  ]),
}));

jest.mock("@/lib/api/services/intelligence", () => ({
  getCallIntelligence: jest.fn().mockResolvedValue({
    callId: "call-test-id",
    processingStatus: "completed",
    summary: "Customer asked about refunds.",
    outcome: "resolved",
    topics: [],
    actionItems: [],
  }),
  reprocessCallIntelligence: jest.fn(),
  downloadCallRecording: jest.fn(),
}));

jest.mock("@/lib/api/services/crm", () => ({
  getCallCrm: jest.fn().mockResolvedValue({ callId: "call-test-id", connectedProviders: [], jobs: [] }),
  syncCallCrm: jest.fn(),
}));

describe("Phase 15 voice UI", () => {
  it("shows live transcript and conversation state on monitoring", async () => {
    render(<LiveMonitoringPage />);
    expect(await screen.findByText("Live Monitoring")).toBeInTheDocument();
    expect(await screen.findByText("speaking")).toBeInTheDocument();
    expect(await screen.findByText(/refund policy/i)).toBeInTheDocument();
    expect(await screen.findByText(/crm_lookup/i)).toBeInTheDocument();
  });

  it("exposes agent voice configuration fields", () => {
    render(<AgentForm onSubmit={jest.fn()} />);
    expect(screen.getByLabelText("Greeting")).toBeInTheDocument();
    expect(screen.getByLabelText("Language")).toBeInTheDocument();
    expect(screen.getByLabelText("Interruption sensitivity")).toBeInTheDocument();
    expect(screen.getByLabelText("Silence timeout (seconds)")).toBeInTheDocument();
    expect(screen.getByLabelText("Max call duration (seconds)")).toBeInTheDocument();
  });

  it("shows disposition, transcript, and timeline on call detail", async () => {
    render(<CallDetailPage />);
    expect(await screen.findByText(/INFORMATION_PROVIDED/i)).toBeInTheDocument();
    expect(await screen.findByText("Call timeline")).toBeInTheDocument();
    expect(await screen.findByText("call.tool.started")).toBeInTheDocument();
  });
});
