import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import CallDetailPage from "@/app/(dashboard)/calls/[id]/page";
import type { CallIntelligence } from "@/types";

jest.mock("next/navigation", () => ({
  useParams: () => ({ id: "call-test-id" }),
}));

jest.mock("@/hooks/use-call-events", () => ({
  useCallEvents: ({ onEvent }: { onEvent: (event: { type: string; payload?: Record<string, unknown> }) => void }) => {
    (globalThis as { __emitCallEvent?: typeof onEvent }).__emitCallEvent = onEvent;
    return { isConnected: true };
  },
}));

jest.mock("@/lib/api/services/calls", () => ({
  getCall: jest.fn(),
  getCallTranscript: jest.fn(),
  getCallRecording: jest.fn(),
}));

jest.mock("@/lib/api/services/intelligence", () => ({
  getCallIntelligence: jest.fn(),
  reprocessCallIntelligence: jest.fn(),
  downloadCallRecording: jest.fn(),
}));

jest.mock("@/store/auth-store", () => ({
  useAuthStore: (selector: (state: { accessToken: string; tenant: { id: string } }) => unknown) =>
    selector({ accessToken: "token-abc", tenant: { id: "tenant-1" } }),
}));

import { getCall, getCallRecording, getCallTranscript } from "@/lib/api/services/calls";
import {
  downloadCallRecording,
  getCallIntelligence,
  reprocessCallIntelligence,
} from "@/lib/api/services/intelligence";

const intelligenceCompleted: CallIntelligence = {
  callId: "call-test-id",
  processingStatus: "completed",
  summary: "Call completed successfully.",
  shortSummary: "Success.",
  outcome: "resolved",
  topics: [],
  actionItems: [],
};

describe("CallDetailPage intelligence integration", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (getCall as jest.Mock).mockResolvedValue({
      id: "call-test-id",
      agentId: "agent-1",
      direction: "outbound",
      status: "completed",
      phoneNumber: "+15551234567",
      durationSeconds: 90,
      createdAt: "2026-01-01T00:00:00Z",
    });
    (getCallTranscript as jest.Mock).mockResolvedValue({
      transcript: "caller: Hello",
      segments: [{ speaker: "caller", text: "Hello", sequence: 0 }],
    });
    (getCallRecording as jest.Mock).mockResolvedValue({
      proxyUrl: "/api/v1/calls/call-test-id/recording/download",
      message: "Recording available",
    });
    (getCallIntelligence as jest.Mock).mockResolvedValue(intelligenceCompleted);
    (reprocessCallIntelligence as jest.Mock).mockResolvedValue(undefined);
    (downloadCallRecording as jest.Mock).mockResolvedValue(new Blob(["audio"], { type: "audio/wav" }));
  });

  it("renders intelligence panel and recording download", async () => {
    render(<CallDetailPage />);
    expect(await screen.findByText("Call Intelligence")).toBeInTheDocument();
    expect(await screen.findByText("Success.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download recording" })).toBeInTheDocument();
  });

  it("refreshes intelligence after websocket event", async () => {
    render(<CallDetailPage />);
    await screen.findByText("Success.");
    expect(getCallIntelligence).toHaveBeenCalledTimes(1);

    const emit = (globalThis as { __emitCallEvent?: (event: { type: string; payload?: Record<string, unknown> }) => void }).__emitCallEvent;
    emit?.({ type: "call.intelligence.completed", payload: { processing_status: "completed" } });

    await waitFor(() => {
      expect(getCallIntelligence.mock.calls.length).toBeGreaterThan(1);
    });
  });

  it("triggers reprocess action", async () => {
    render(<CallDetailPage />);
    await screen.findByText("Success.");
    await fireEvent.click(screen.getByRole("button", { name: "Reprocess" }));
    expect(reprocessCallIntelligence).toHaveBeenCalledWith("token-abc", "call-test-id");
  });

  it("downloads recording via authenticated API", async () => {
    const createObjectURL = jest.fn(() => "blob:mock");
    const revokeObjectURL = jest.fn();
    Object.defineProperty(URL, "createObjectURL", { value: createObjectURL, configurable: true });
    Object.defineProperty(URL, "revokeObjectURL", { value: revokeObjectURL, configurable: true });

    render(<CallDetailPage />);
    await screen.findByText("Download recording");
    await fireEvent.click(screen.getByRole("button", { name: "Download recording" }));
    expect(downloadCallRecording).toHaveBeenCalledWith("token-abc", "call-test-id");
  });
});
