"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Wifi, WifiOff } from "lucide-react";
import { formatDuration } from "@cognicall/shared";
import { PageHeader } from "@/components/shared/page-header";
import {
  BackendPendingBanner,
  ErrorState,
  LoadingState,
} from "@/components/shared/status-states";
import { CallIntelligencePanel } from "@/components/features/calls/call-intelligence-panel";
import { CallCrmPanel } from "@/components/features/crm/call-crm-panel";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useCallEvents, type CallWebSocketEvent } from "@/hooks/use-call-events";
import { getCall, getCallEvents, getCallRecording, getCallTranscript } from "@/lib/api/services/calls";
import { getCallHandoffs } from "@/lib/api/services/workforce";
import {
  downloadCallRecording,
  getCallIntelligence,
  reprocessCallIntelligence,
} from "@/lib/api/services/intelligence";
import { getCallCrm, syncCallCrm } from "@/lib/api/services/crm";
import { BackendNotImplementedError } from "@/lib/api/errors";
import { ROUTES } from "@/lib/constants";
import { useAuthStore } from "@/store/auth-store";
import type { Call, CallCrm, CallIntelligence } from "@/types";

interface CallDetailData {
  call: Call;
  transcript: Awaited<ReturnType<typeof getCallTranscript>> | null;
  recording: Awaited<ReturnType<typeof getCallRecording>> | null;
  intelligence: CallIntelligence | null;
  crm: CallCrm | null;
  events: Awaited<ReturnType<typeof getCallEvents>>;
  handoffs: Awaited<ReturnType<typeof getCallHandoffs>>;
  transcriptPending: boolean;
  recordingPending: boolean;
  intelligencePending: boolean;
  crmPending: boolean;
}

interface TranscriptLine {
  speaker: string;
  text: string;
  sequence?: number;
}

export default function CallDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const accessToken = useAuthStore((s) => s.accessToken);
  const tenantId = useAuthStore((s) => s.tenant?.id ?? s.user?.tenantId ?? null);

  const [liveStatus, setLiveStatus] = useState<string | null>(null);
  const [liveDuration, setLiveDuration] = useState<number | null>(null);
  const [transcriptLines, setTranscriptLines] = useState<TranscriptLine[]>([]);
  const [recordingStatus, setRecordingStatus] = useState<string | null>(null);
  const [intelligence, setIntelligence] = useState<CallIntelligence | null>(null);
  const [crm, setCrm] = useState<CallCrm | null>(null);
  const [reprocessing, setReprocessing] = useState(false);
  const [syncingCrm, setSyncingCrm] = useState(false);

  const fetchCallDetail = useCallback(
    async (token: string): Promise<CallDetailData> => {
      const call = await getCall(token, id);
      let transcript: CallDetailData["transcript"] = null;
      let recording: CallDetailData["recording"] = null;
      let intel: CallIntelligence | null = null;
      let crmData: CallCrm | null = null;
      let transcriptPending = false;
      let recordingPending = false;
      let intelligencePending = false;
      let crmPending = false;
      let events: CallDetailData["events"] = [];
      let handoffs: CallDetailData["handoffs"] = [];

      try {
        transcript = await getCallTranscript(token, id);
      } catch (err) {
        if (err instanceof BackendNotImplementedError) transcriptPending = true;
      }

      try {
        recording = await getCallRecording(token, id);
      } catch (err) {
        if (err instanceof BackendNotImplementedError) recordingPending = true;
      }

      try {
        intel = await getCallIntelligence(token, id);
      } catch (err) {
        if (err instanceof BackendNotImplementedError) intelligencePending = true;
      }

      try {
        crmData = await getCallCrm(token, id);
      } catch (err) {
        if (err instanceof BackendNotImplementedError) crmPending = true;
      }

      try {
        events = await getCallEvents(token, id);
      } catch {
        events = [];
      }

      try {
        handoffs = await getCallHandoffs(token, id);
      } catch {
        handoffs = [];
      }

      return {
        call,
        transcript,
        recording,
        intelligence: intel,
        crm: crmData,
        events,
        handoffs,
        transcriptPending,
        recordingPending,
        intelligencePending,
        crmPending,
      };
    },
    [id]
  );

  const { data, loading, error, backendPending, refresh } =
    useAsyncQuery<CallDetailData>(fetchCallDetail);

  useEffect(() => {
    if (data?.intelligence) {
      setIntelligence(data.intelligence);
    }
  }, [data?.intelligence]);

  useEffect(() => {
    if (data?.crm) {
      setCrm(data.crm);
    }
  }, [data?.crm]);

  useEffect(() => {
    if (!data?.transcript?.segments?.length) return;
    setTranscriptLines(
      data.transcript.segments.map((s) => ({
        speaker: String(s.speaker ?? "unknown"),
        text: String(s.text ?? ""),
        sequence: s.sequence != null ? Number(s.sequence) : undefined,
      }))
    );
  }, [data?.transcript?.segments]);

  const handleCallEvent = useCallback(
    (event: CallWebSocketEvent) => {
      const payload = event.payload ?? {};
      if (payload.status && typeof payload.status === "string") {
        setLiveStatus(payload.status);
      }
      if (payload.duration_seconds != null) {
        setLiveDuration(Number(payload.duration_seconds));
      }
      if (event.type === "call.transcript.final" && payload.text) {
        setTranscriptLines((prev) => {
          const seq = payload.sequence != null ? Number(payload.sequence) : prev.length;
          const next = [...prev.filter((l) => l.sequence !== seq)];
          next.push({
            speaker: String(payload.speaker ?? "caller"),
            text: String(payload.text),
            sequence: seq,
          });
          return next.sort((a, b) => (a.sequence ?? 0) - (b.sequence ?? 0));
        });
      }
      if (event.type === "call.recording.started") {
        setRecordingStatus("started");
      }
      if (event.type === "call.recording.completed") {
        setRecordingStatus("completed");
        void refresh();
      }
      if (event.type.startsWith("crm.")) {
        if (accessToken) {
          void getCallCrm(accessToken, id)
            .then(setCrm)
            .catch(() => undefined);
        }
        return;
      }
      if (
        event.type.startsWith("call.intelligence.") ||
        (event.type.startsWith("call.") && event.type.includes("completed"))
      ) {
        void refresh();
      }
    },
    [refresh, accessToken, id]
  );

  const { isConnected } = useCallEvents({
    tenantId,
    token: accessToken,
    callId: id,
    onEvent: handleCallEvent,
    enabled: Boolean(tenantId && accessToken),
  });

  const displayCall = useMemo(() => {
    if (!data?.call) return null;
    return {
      ...data.call,
      status: (liveStatus as Call["status"]) ?? data.call.status,
      durationSeconds: liveDuration ?? data.call.durationSeconds,
    };
  }, [data?.call, liveStatus, liveDuration]);

  const handleReprocess = async () => {
    if (!accessToken) return;
    setReprocessing(true);
    try {
      await reprocessCallIntelligence(accessToken, id);
      await refresh();
    } finally {
      setReprocessing(false);
    }
  };

  const handleCrmSync = async () => {
    if (!accessToken) return;
    setSyncingCrm(true);
    try {
      await syncCallCrm(accessToken, id, { force: true });
      const next = await getCallCrm(accessToken, id);
      setCrm(next);
    } finally {
      setSyncingCrm(false);
    }
  };

  const handleDownloadRecording = async () => {
    if (!accessToken) return;
    try {
      const blob = await downloadCallRecording(accessToken, id);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `call-${id.slice(0, 8)}.wav`;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch {
      if (data?.recording?.proxyUrl) {
        window.open(data.recording.proxyUrl, "_blank");
      }
    }
  };

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <Button variant="ghost" size="sm" asChild>
          <Link href={ROUTES.CALLS}>
            <ArrowLeft className="mr-2 h-4 w-4" />
            Back to calls
          </Link>
        </Button>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          {isConnected ? (
            <>
              <Wifi className="h-3.5 w-3.5 text-green-600" />
              Live updates connected
            </>
          ) : (
            <>
              <WifiOff className="h-3.5 w-3.5" />
              Reconnecting...
            </>
          )}
        </div>
      </div>

      {backendPending && (
        <div className="mb-6">
          <BackendPendingBanner feature="Call details" message={error ?? undefined} />
        </div>
      )}

      {loading && <LoadingState message="Loading call..." />}

      {error && !backendPending && !loading && (
        <ErrorState message={error} onRetry={() => void refresh()} />
      )}

      {!loading && displayCall && data && !backendPending && (
        <>
          <PageHeader
            title={displayCall.phoneNumber || `Call ${displayCall.id.slice(0, 8)}`}
            description={`Agent ${displayCall.agentId.slice(0, 8)} · ${displayCall.direction}`}
          />

          <div className="mb-6 flex flex-wrap gap-2">
            <Badge>{displayCall.status.replace(/_/g, " ")}</Badge>
            <Badge variant="outline">{displayCall.direction}</Badge>
            {displayCall.durationSeconds != null && (
              <Badge variant="secondary">{formatDuration(displayCall.durationSeconds)}</Badge>
            )}
            {recordingStatus && (
              <Badge variant="secondary">Recording: {recordingStatus}</Badge>
            )}
            {intelligence?.processingStatus && (
              <Badge variant="secondary">
                Intelligence: {intelligence.processingStatus.replace(/_/g, " ")}
              </Badge>
            )}
            {displayCall.disposition && (
              <Badge variant="secondary">Disposition: {displayCall.disposition}</Badge>
            )}
            {displayCall.conversationState && (
              <Badge variant="outline">{displayCall.conversationState.replace(/_/g, " ")}</Badge>
            )}
          </div>

          {displayCall.failureReason && (
            <Card className="mb-6 border-destructive/30">
              <CardContent className="pt-6 text-sm text-destructive">
                {displayCall.failureReason}
              </CardContent>
            </Card>
          )}

          <div className="mb-8">
            <h2 className="mb-4 text-lg font-semibold">Call Intelligence</h2>
            {data.intelligencePending ? (
              <BackendPendingBanner
                feature="Call intelligence"
                message="The intelligence endpoint is not yet available on the backend."
              />
            ) : (
              <CallIntelligencePanel
                intelligence={intelligence}
                loading={false}
                onReprocess={handleReprocess}
                reprocessing={reprocessing}
              />
            )}
          </div>

          <div className="mb-8">
            {data.crmPending ? (
              <BackendPendingBanner
                feature="CRM synchronization"
                message="The CRM endpoint is not yet available on the backend."
              />
            ) : (
              <CallCrmPanel
                crm={crm}
                loading={false}
                syncing={syncingCrm}
                onSync={() => void handleCrmSync()}
              />
            )}
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Transcript</CardTitle>
              </CardHeader>
              <CardContent>
                {data.transcriptPending ? (
                  <BackendPendingBanner
                    feature="Call transcript"
                    message="The transcript endpoint is not yet available on the backend."
                  />
                ) : transcriptLines.length > 0 ? (
                  <div className="space-y-3">
                    {transcriptLines.map((line, idx) => (
                      <div key={`${line.sequence ?? idx}-${line.speaker}`} className="text-sm">
                        <span className="font-medium capitalize">{line.speaker}: </span>
                        <span className="text-muted-foreground">{line.text}</span>
                      </div>
                    ))}
                  </div>
                ) : data.transcript?.transcript ? (
                  <pre className="whitespace-pre-wrap text-sm text-muted-foreground">
                    {data.transcript.transcript}
                  </pre>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    No transcript yet. Transcripts appear here during live calls.
                  </p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Recording</CardTitle>
              </CardHeader>
              <CardContent>
                {data.recordingPending ? (
                  <BackendPendingBanner
                    feature="Call recording"
                    message="The recording endpoint is not yet available on the backend."
                  />
                ) : data.recording?.proxyUrl || data.recording?.url ? (
                  <div className="space-y-2">
                    <p className="text-sm text-muted-foreground">
                      Recording available via authenticated download.
                    </p>
                    <Button variant="outline" size="sm" onClick={() => void handleDownloadRecording()}>
                      Download recording
                    </Button>
                  </div>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    {data.recording?.message ?? "No recording available."}
                  </p>
                )}
              </CardContent>
            </Card>
          </div>

          {(data.handoffs?.length > 0 || data.events.some((event) => event.eventType.includes("handoff") || event.eventType.includes("routed"))) && (
            <Card className="mt-6">
              <CardHeader>
                <CardTitle>Agent handoff timeline</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {data.events
                  .filter(
                    (event) =>
                      event.eventType.includes("handoff") ||
                      event.eventType.includes("routed") ||
                      event.eventType.includes("routing")
                  )
                  .map((event) => (
                    <div key={event.id} className="text-sm">
                      <span className="font-medium">{event.eventType}</span>
                      <span className="ml-2 text-muted-foreground">{event.createdAt}</span>
                      {event.payload?.intent != null && (
                        <span className="ml-2 text-muted-foreground">{String(event.payload.intent)} intent detected</span>
                      )}
                      {event.payload?.destination_agent_id != null && (
                        <span className="ml-2 text-muted-foreground">
                          agent {String(event.payload.destination_agent_id)}
                        </span>
                      )}
                    </div>
                  ))}
                {data.handoffs?.map((handoff) => (
                  <div key={String(handoff.id)} className="text-sm">
                    <span className="font-medium">Context transferred</span>
                    <span className="ml-2 text-muted-foreground">{String(handoff.status)}</span>
                    {handoff.reason != null && (
                      <span className="ml-2 text-muted-foreground">{String(handoff.reason)}</span>
                    )}
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          {data.events.length > 0 && (
            <Card className="mt-6">
              <CardHeader>
                <CardTitle>Call timeline</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {data.events.map((event) => (
                  <div key={event.id} className="text-sm">
                    <span className="font-medium">{event.eventType}</span>
                    <span className="ml-2 text-muted-foreground">{event.createdAt}</span>
                    {event.payload?.name != null && (
                      <span className="ml-2 text-muted-foreground">tool {String(event.payload.name)}</span>
                    )}
                    {event.payload?.error != null && (
                      <span className="ml-2 text-destructive">{String(event.payload.error)}</span>
                    )}
                  </div>
                ))}
              </CardContent>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
