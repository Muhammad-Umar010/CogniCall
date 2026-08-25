"use client";

import { useState } from "react";
import { Phone } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { toast } from "@/hooks/use-toast";
import { initiateOutboundCall } from "@/lib/api/services/calls";
import type { Agent } from "@/types";

interface OutboundCallDialogProps {
  accessToken: string;
  agents: Agent[];
  telephonyConfigured: boolean;
  onCreated?: () => void;
}

export function OutboundCallDialog({
  accessToken,
  agents,
  telephonyConfigured,
  onCreated,
}: OutboundCallDialogProps) {
  const [open, setOpen] = useState(false);
  const [agentId, setAgentId] = useState("");
  const [phoneNumber, setPhoneNumber] = useState("");
  const [loading, setLoading] = useState(false);

  const activeAgents = agents.filter((a) => a.isActive);

  const handleSubmit = async () => {
    if (!accessToken || !agentId || !phoneNumber.trim()) return;
    setLoading(true);
    try {
      const call = await initiateOutboundCall(accessToken, {
        agentId,
        phoneNumber: phoneNumber.trim(),
      });
      toast({
        title: call.status === "failed" ? "Call not placed" : "Outbound call initiated",
        description:
          call.status === "failed"
            ? call.failureReason || "Telephony provider is not configured."
            : `Call ${call.id.slice(0, 8)}… status: ${call.status}`,
        variant: call.status === "failed" ? "destructive" : "default",
      });
      if (call.status === "failed") {
        return;
      }
      setOpen(false);
      setPhoneNumber("");
      onCreated?.();
    } catch (err) {
      toast({
        title: "Call failed",
        description: err instanceof Error ? err.message : "Unable to place call",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button disabled={!telephonyConfigured || activeAgents.length === 0}>
          <Phone className="mr-2 h-4 w-4" />
          Place Call
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Place outbound call</DialogTitle>
          <DialogDescription>
            {telephonyConfigured
              ? "Calls are placed via the configured telephony provider."
              : "Twilio is not configured. Configure TWILIO credentials to place real calls."}
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          <div className="space-y-2">
            <Label>Agent</Label>
            <Select value={agentId} onValueChange={setAgentId}>
              <SelectTrigger>
                <SelectValue placeholder="Select deployed agent" />
              </SelectTrigger>
              <SelectContent>
                {activeAgents.map((agent) => (
                  <SelectItem key={agent.id} value={agent.id}>
                    {agent.name}
                    {agent.phoneNumber ? ` (${agent.phoneNumber})` : ""}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="destination">Destination (E.164)</Label>
            <Input
              id="destination"
              placeholder="+15551234567"
              value={phoneNumber}
              onChange={(e) => setPhoneNumber(e.target.value)}
            />
          </div>
        </div>
        <div className="flex justify-end">
          <Button onClick={handleSubmit} disabled={loading || !telephonyConfigured || !agentId}>
            {loading ? "Calling…" : "Call"}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
