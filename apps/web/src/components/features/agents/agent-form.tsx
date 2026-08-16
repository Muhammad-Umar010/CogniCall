"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { AGENT_STATUSES } from "@/lib/constants";
import type { Agent } from "@/types";

export interface AgentFormValues {
  name: string;
  description: string;
  voiceId: string;
  systemPrompt: string;
  isActive: boolean;
  status: Agent["status"];
}

interface AgentFormProps {
  initialValues?: Partial<AgentFormValues>;
  onSubmit: (values: AgentFormValues) => Promise<void>;
  submitLabel?: string;
  loading?: boolean;
}

const defaultValues: AgentFormValues = {
  name: "",
  description: "",
  voiceId: "",
  systemPrompt: "",
  isActive: false,
  status: "draft",
};

export function AgentForm({
  initialValues,
  onSubmit,
  submitLabel = "Save Agent",
  loading = false,
}: AgentFormProps) {
  const [values, setValues] = useState<AgentFormValues>({
    ...defaultValues,
    ...initialValues,
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await onSubmit(values);
  };

  return (
    <form onSubmit={handleSubmit} className="max-w-2xl space-y-6">
      <div className="space-y-2">
        <Label htmlFor="name">Name</Label>
        <Input
          id="name"
          value={values.name}
          onChange={(e) => setValues((v) => ({ ...v, name: e.target.value }))}
          placeholder="Customer Support Agent"
          required
          disabled={loading}
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="description">Description</Label>
        <Textarea
          id="description"
          value={values.description}
          onChange={(e) => setValues((v) => ({ ...v, description: e.target.value }))}
          placeholder="Handles inbound support calls..."
          rows={3}
          disabled={loading}
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="voiceId">Voice ID</Label>
        <Input
          id="voiceId"
          value={values.voiceId}
          onChange={(e) => setValues((v) => ({ ...v, voiceId: e.target.value }))}
          placeholder="elevenlabs-voice-id"
          disabled={loading}
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="systemPrompt">System Prompt</Label>
        <Textarea
          id="systemPrompt"
          value={values.systemPrompt}
          onChange={(e) => setValues((v) => ({ ...v, systemPrompt: e.target.value }))}
          placeholder="You are a helpful customer support agent..."
          rows={6}
          disabled={loading}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="status">Status</Label>
          <Select
            value={values.status}
            onValueChange={(status) =>
              setValues((v) => ({ ...v, status: status as Agent["status"] }))
            }
            disabled={loading}
          >
            <SelectTrigger id="status">
              <SelectValue placeholder="Select status" />
            </SelectTrigger>
            <SelectContent>
              {AGENT_STATUSES.map((status) => (
                <SelectItem key={status} value={status}>
                  {status.charAt(0).toUpperCase() + status.slice(1)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="flex items-center justify-between rounded-lg border p-4">
          <div className="space-y-0.5">
            <Label htmlFor="isActive">Active</Label>
            <p className="text-xs text-muted-foreground">Enable this agent for calls</p>
          </div>
          <Switch
            id="isActive"
            checked={values.isActive}
            onCheckedChange={(isActive) => setValues((v) => ({ ...v, isActive }))}
            disabled={loading}
          />
        </div>
      </div>

      <Button type="submit" disabled={loading}>
        {loading ? "Saving..." : submitLabel}
      </Button>
    </form>
  );
}
