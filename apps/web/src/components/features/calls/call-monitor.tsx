"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { formatDuration } from "@cognicall/shared";

interface CallMonitorProps {
  callId: string;
  direction: "inbound" | "outbound";
  status: string;
  phoneNumber?: string;
  durationSeconds?: number;
}

export function CallMonitor({
  callId,
  direction,
  status,
  phoneNumber,
  durationSeconds,
}: CallMonitorProps) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle className="text-sm font-medium">{callId.slice(0, 8)}...</CardTitle>
        <Badge variant={status === "in_progress" ? "success" : "secondary"}>{status}</Badge>
      </CardHeader>
      <CardContent className="space-y-1 text-sm text-muted-foreground">
        <p>Direction: {direction}</p>
        {phoneNumber && <p>Number: {phoneNumber}</p>}
        {durationSeconds !== undefined && <p>Duration: {formatDuration(durationSeconds)}</p>}
      </CardContent>
    </Card>
  );
}
