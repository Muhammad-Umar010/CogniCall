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
  language: string;
  greeting: string;
  personality: string;
  speakingStyle: string;
  responseBehavior: string;
  interruptionSensitivity: string;
  silenceTimeoutSeconds: string;
  maxCallDurationSeconds: string;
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
  language: "en",
  greeting: "",
  personality: "",
  speakingStyle: "",
  responseBehavior: "",
  interruptionSensitivity: "medium",
  silenceTimeoutSeconds: "1.2",
  maxCallDurationSeconds: "600",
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

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="language">Language</Label>
          <Input
            id="language"
            value={values.language}
            onChange={(e) => setValues((v) => ({ ...v, language: e.target.value }))}
            placeholder="en"
            disabled={loading}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="speakingStyle">Speaking style</Label>
          <Input
            id="speakingStyle"
            value={values.speakingStyle}
            onChange={(e) => setValues((v) => ({ ...v, speakingStyle: e.target.value }))}
            placeholder="calm, concise"
            disabled={loading}
          />
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor="greeting">Greeting</Label>
        <Textarea
          id="greeting"
          value={values.greeting}
          onChange={(e) => setValues((v) => ({ ...v, greeting: e.target.value }))}
          placeholder="Hi, thanks for calling. How can I help you today?"
          rows={2}
          disabled={loading}
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="personality">Personality</Label>
        <Textarea
          id="personality"
          value={values.personality}
          onChange={(e) => setValues((v) => ({ ...v, personality: e.target.value }))}
          placeholder="Professional, warm, and direct."
          rows={2}
          disabled={loading}
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="responseBehavior">Response behavior</Label>
        <Textarea
          id="responseBehavior"
          value={values.responseBehavior}
          onChange={(e) => setValues((v) => ({ ...v, responseBehavior: e.target.value }))}
          placeholder="Keep answers short. Confirm actions before ending the call."
          rows={2}
          disabled={loading}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="space-y-2">
          <Label htmlFor="interruptionSensitivity">Interruption sensitivity</Label>
          <Select
            value={values.interruptionSensitivity}
            onValueChange={(interruptionSensitivity) =>
              setValues((v) => ({ ...v, interruptionSensitivity }))
            }
            disabled={loading}
          >
            <SelectTrigger id="interruptionSensitivity">
              <SelectValue placeholder="medium" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="low">Low</SelectItem>
              <SelectItem value="medium">Medium</SelectItem>
              <SelectItem value="high">High</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="space-y-2">
          <Label htmlFor="silenceTimeoutSeconds">Silence timeout (seconds)</Label>
          <Input
            id="silenceTimeoutSeconds"
            type="number"
            min="0.4"
            step="0.1"
            value={values.silenceTimeoutSeconds}
            onChange={(e) => setValues((v) => ({ ...v, silenceTimeoutSeconds: e.target.value }))}
            disabled={loading}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="maxCallDurationSeconds">Max call duration (seconds)</Label>
          <Input
            id="maxCallDurationSeconds"
            type="number"
            min="30"
            value={values.maxCallDurationSeconds}
            onChange={(e) => setValues((v) => ({ ...v, maxCallDurationSeconds: e.target.value }))}
            disabled={loading}
          />
        </div>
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
