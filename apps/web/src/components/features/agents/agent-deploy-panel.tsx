"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { toast } from "@/hooks/use-toast";
import { deployAgent } from "@/lib/api/services/agents";
import { getTelephonyStatus } from "@/lib/api/services/telephony";
import type { Agent } from "@/types";

interface AgentDeployPanelProps {
  accessToken: string;
  agent: Agent;
  onDeployed?: () => void;
}

export function AgentDeployPanel({ accessToken, agent, onDeployed }: AgentDeployPanelProps) {
  const [phoneNumber, setPhoneNumber] = useState(agent.phoneNumber ?? "");
  const [loading, setLoading] = useState(false);
  const [telephonyConfigured, setTelephonyConfigured] = useState<boolean | null>(null);

  const loadTelephony = async () => {
    const status = await getTelephonyStatus(accessToken);
    setTelephonyConfigured(status.configured);
  };

  useEffect(() => {
    void loadTelephony();
  }, [accessToken]);

  const handleDeploy = async () => {
    setLoading(true);
    try {
      const result = await deployAgent(accessToken, agent.id, phoneNumber || undefined);
      toast({
        title: "Agent deployment updated",
        description: String(result.message ?? "Deployment saved."),
      });
      onDeployed?.();
    } catch (err) {
      toast({
        title: "Deployment failed",
        description: err instanceof Error ? err.message : "Unable to deploy agent",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card className="mt-6">
      <CardHeader>
        <CardTitle>Telephony deployment</CardTitle>
        <CardDescription>
          Assign an inbound phone number and activate the agent for PSTN calls.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap gap-2">
          <Badge variant={agent.isActive ? "default" : "secondary"}>
            {agent.isActive ? "Active" : "Inactive"}
          </Badge>
          <Badge variant="outline">{agent.status}</Badge>
          {telephonyConfigured === false && (
            <Badge variant="destructive">Twilio not configured</Badge>
          )}
          {agent.phoneNumber && <Badge variant="outline">{agent.phoneNumber}</Badge>}
        </div>
        <div className="space-y-2">
          <Label htmlFor="deploy-phone">Inbound phone number (E.164)</Label>
          <Input
            id="deploy-phone"
            placeholder="+15551234567"
            value={phoneNumber}
            onChange={(e) => setPhoneNumber(e.target.value)}
          />
        </div>
        <Button onClick={handleDeploy} disabled={loading}>
          {loading ? "Deploying…" : "Deploy for telephony"}
        </Button>
      </CardContent>
    </Card>
  );
}
