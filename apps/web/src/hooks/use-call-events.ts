"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { WS_URL } from "@/lib/constants";

export interface CallWebSocketEvent {
  type: string;
  tenant_id?: string;
  call_id?: string;
  payload?: Record<string, unknown>;
  timestamp?: string;
}

interface UseCallEventsOptions {
  tenantId: string | null;
  token: string | null;
  callId?: string;
  onEvent?: (event: CallWebSocketEvent) => void;
  enabled?: boolean;
}

export function useCallEvents({
  tenantId,
  token,
  callId,
  onEvent,
  enabled = true,
}: UseCallEventsOptions) {
  const [isConnected, setIsConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState<CallWebSocketEvent | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  const connect = useCallback(() => {
    if (!enabled || !tenantId || !token) return;

    const url = `${WS_URL}/api/v1/ws/calls/${tenantId}?token=${encodeURIComponent(token)}`;
    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => setIsConnected(true);

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data) as CallWebSocketEvent;
        if (callId && data.call_id && data.call_id !== callId) {
          const payloadCallId = data.payload?.call_id;
          if (payloadCallId && String(payloadCallId) !== callId) {
            return;
          }
          if (data.call_id !== callId && !payloadCallId) {
            return;
          }
        }
        setLastEvent(data);
        onEventRef.current?.(data);
      } catch {
        // ignore malformed messages
      }
    };

    ws.onclose = () => {
      setIsConnected(false);
      reconnectRef.current = setTimeout(connect, 3000);
    };

    ws.onerror = () => ws.close();
  }, [enabled, tenantId, token, callId]);

  useEffect(() => {
    connect();
    return () => {
      if (reconnectRef.current) clearTimeout(reconnectRef.current);
      wsRef.current?.close();
    };
  }, [connect]);

  useEffect(() => {
    if (!isConnected || !wsRef.current) return;
    const interval = setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: "ping" }));
      }
    }, 25000);
    return () => clearInterval(interval);
  }, [isConnected]);

  return { isConnected, lastEvent };
}
