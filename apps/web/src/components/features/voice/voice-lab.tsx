"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Mic, MicOff, PhoneOff, Radio } from "lucide-react";
import { PageHeader } from "@/components/shared/page-header";
import { BackendPendingBanner, ErrorState } from "@/components/shared/status-states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Badge } from "@/components/ui/badge";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useAuthStore } from "@/store/auth-store";
import { listAgents } from "@/lib/api/services/agents";
import { AI_WS_URL } from "@/lib/constants";
import type { Agent } from "@/types";

type SessionState = "idle" | "connecting" | "connected" | "recording" | "processing" | "speaking" | "error" | "ended";

export function VoiceLab() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const fetchAgents = useCallback((token: string) => listAgents(token), []);
  const { data, loading, error, backendPending } = useAsyncQuery(fetchAgents);

  const [selectedAgentId, setSelectedAgentId] = useState<string>("");
  const [enableTools, setEnableTools] = useState(false);
  const [sessionState, setSessionState] = useState<SessionState>("idle");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [configRequired, setConfigRequired] = useState<string[]>([]);
  const [partialTranscript, setPartialTranscript] = useState("");
  const [finalTranscript, setFinalTranscript] = useState("");
  const [responseText, setResponseText] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [micGranted, setMicGranted] = useState<boolean | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioQueueRef = useRef<string[]>([]);
  const playingRef = useRef(false);

  const agents: Agent[] = data?.items ?? [];

  useEffect(() => {
    if (!selectedAgentId && agents.length > 0) {
      setSelectedAgentId(agents[0].id);
    }
  }, [agents, selectedAgentId]);

  const playNextAudio = useCallback(() => {
    if (playingRef.current || audioQueueRef.current.length === 0) return;
    playingRef.current = true;
    setSessionState("speaking");
    const b64 = audioQueueRef.current.shift();
    if (!b64) {
      playingRef.current = false;
      return;
    }
    const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    const blob = new Blob([bytes], { type: "audio/mpeg" });
    const url = URL.createObjectURL(blob);
    const audio = new Audio(url);
    audioRef.current = audio;
    audio.onended = () => {
      URL.revokeObjectURL(url);
      playingRef.current = false;
      if (audioQueueRef.current.length > 0) {
        playNextAudio();
      } else {
        setSessionState("connected");
      }
    };
    audio.onerror = () => {
      playingRef.current = false;
      setSessionState("connected");
    };
    void audio.play();
  }, []);

  const handleWsMessage = useCallback(
    (event: MessageEvent) => {
      let msg: Record<string, unknown>;
      try {
        msg = JSON.parse(event.data as string);
      } catch {
        return;
      }
      const type = msg.type as string;
      switch (type) {
        case "session.started":
          setSessionId(msg.session_id as string);
          setConfigRequired((msg.configuration_required as string[]) || []);
          setSessionState("connected");
          break;
        case "transcript.partial":
          setPartialTranscript(msg.text as string);
          break;
        case "transcript.final":
          setFinalTranscript(msg.text as string);
          setPartialTranscript("");
          break;
        case "response.start":
          setResponseText("");
          setSessionState("processing");
          break;
        case "response.text.delta":
          setResponseText((prev) => prev + (msg.delta as string));
          break;
        case "response.end":
          setSessionState("connected");
          break;
        case "audio.output":
          if (msg.data) {
            audioQueueRef.current.push(msg.data as string);
            playNextAudio();
          }
          break;
        case "error":
          setErrorMessage((msg.message as string) || "Voice session error");
          setSessionState("error");
          break;
        case "session.ended":
          setSessionState("ended");
          setSessionId(null);
          break;
        default:
          break;
      }
    },
    [playNextAudio]
  );

  const stopRecording = useCallback(() => {
    const recorder = mediaRecorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      recorder.stop();
    }
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    mediaRecorderRef.current = null;
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "audio.end" }));
    }
  }, []);

  const startRecording = useCallback(async () => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      setMicGranted(true);
      streamRef.current = stream;
      const recorder = new MediaRecorder(stream, { mimeType: "audio/webm;codecs=opus" });
      mediaRecorderRef.current = recorder;
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0 && wsRef.current?.readyState === WebSocket.OPEN) {
          const reader = new FileReader();
          reader.onload = () => {
            const result = reader.result as string;
            const b64 = result.split(",")[1];
            wsRef.current?.send(JSON.stringify({ type: "audio.input", data: b64 }));
          };
          reader.readAsDataURL(e.data);
        }
      };
      recorder.start(250);
      setSessionState("recording");
    } catch {
      setMicGranted(false);
      setErrorMessage("Microphone permission denied");
      setSessionState("error");
    }
  }, []);

  const startSession = async () => {
    if (!accessToken || !selectedAgentId) return;
    setErrorMessage(null);
    setFinalTranscript("");
    setPartialTranscript("");
    setResponseText("");
    setSessionState("connecting");

    const wsUrl = `${AI_WS_URL}/api/v1/voice/ws?token=${encodeURIComponent(accessToken)}`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      ws.send(
        JSON.stringify({
          type: "session.start",
          agent_id: selectedAgentId,
          enable_tools: enableTools,
          content_type: "audio/webm",
        })
      );
    };
    ws.onmessage = handleWsMessage;
    ws.onerror = () => {
      setErrorMessage("WebSocket connection failed");
      setSessionState("error");
    };
    ws.onclose = () => {
      if (sessionState !== "ended") {
        setSessionState("ended");
      }
    };
  };

  const endSession = () => {
    stopRecording();
    audioRef.current?.pause();
    audioQueueRef.current = [];
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "session.end" }));
      wsRef.current.close();
    }
    wsRef.current = null;
    setSessionState("ended");
  };

  const bargeIn = () => {
    audioRef.current?.pause();
    audioQueueRef.current = [];
    playingRef.current = false;
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "barge_in" }));
    }
    setSessionState("connected");
  };

  const stateBadge = {
    idle: "secondary",
    connecting: "secondary",
    connected: "default",
    recording: "destructive",
    processing: "secondary",
    speaking: "default",
    error: "destructive",
    ended: "outline",
  } as const;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Voice Lab"
        description="Test realtime voice sessions with streaming STT, LLM, and TTS."
      />

      {backendPending && <BackendPendingBanner feature="Voice Lab" message={error ?? undefined} />}
      {error && !backendPending && <ErrorState message={error} />}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Session Setup</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label>Agent</Label>
              <Select value={selectedAgentId} onValueChange={setSelectedAgentId} disabled={loading || sessionState === "recording"}>
                <SelectTrigger>
                  <SelectValue placeholder={loading ? "Loading agents..." : "Select agent"} />
                </SelectTrigger>
                <SelectContent>
                  {agents.map((agent) => (
                    <SelectItem key={agent.id} value={agent.id}>
                      {agent.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="flex items-center justify-between">
              <Label htmlFor="enable-tools">Enable RAG / tools</Label>
              <Switch id="enable-tools" checked={enableTools} onCheckedChange={setEnableTools} />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={stateBadge[sessionState]}>{sessionState}</Badge>
              {sessionId && <Badge variant="outline">Session: {sessionId.slice(0, 8)}…</Badge>}
              {micGranted === false && <Badge variant="destructive">Mic denied</Badge>}
              {configRequired.length > 0 && (
                <Badge variant="destructive">Missing: {configRequired.join(", ")}</Badge>
              )}
            </div>

            <div className="flex flex-wrap gap-2">
              <Button onClick={startSession} disabled={!accessToken || !selectedAgentId || sessionState === "connecting" || sessionState === "connected" || sessionState === "recording"}>
                <Radio className="mr-2 h-4 w-4" />
                Start Session
              </Button>
              <Button variant="secondary" onClick={startRecording} disabled={sessionState !== "connected" && sessionState !== "speaking"}>
                <Mic className="mr-2 h-4 w-4" />
                Speak
              </Button>
              <Button variant="secondary" onClick={stopRecording} disabled={sessionState !== "recording"}>
                <MicOff className="mr-2 h-4 w-4" />
                Stop Speaking
              </Button>
              <Button variant="outline" onClick={bargeIn} disabled={sessionState !== "speaking" && sessionState !== "processing"}>
                Barge In
              </Button>
              <Button variant="destructive" onClick={endSession} disabled={sessionState === "idle" || sessionState === "ended"}>
                <PhoneOff className="mr-2 h-4 w-4" />
                End Session
              </Button>
            </div>

            {errorMessage && <p className="text-sm text-destructive">{errorMessage}</p>}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Live Transcript & Response</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <Label>Partial transcript</Label>
              <p className="mt-1 min-h-[2rem] text-sm text-muted-foreground">{partialTranscript || "—"}</p>
            </div>
            <div>
              <Label>Final transcript</Label>
              <p className="mt-1 min-h-[2rem] text-sm">{finalTranscript || "—"}</p>
            </div>
            <div>
              <Label>Assistant response</Label>
              <p className="mt-1 min-h-[4rem] whitespace-pre-wrap text-sm">{responseText || "—"}</p>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
