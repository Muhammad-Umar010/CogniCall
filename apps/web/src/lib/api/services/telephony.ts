import { api } from "@/lib/api-client";

export interface TelephonyStatus {
  provider: string;
  configured: boolean;
  configurationRequired?: string[];
  recordingEnabled: boolean;
}

export async function getTelephonyStatus(token: string): Promise<TelephonyStatus> {
  const data = await api.get<Record<string, unknown>>("/api/v1/telephony/status", { token });
  return {
    provider: String(data.provider ?? "twilio"),
    configured: Boolean(data.configured),
    configurationRequired: Array.isArray(data.configuration_required)
      ? data.configuration_required.map(String)
      : undefined,
    recordingEnabled: Boolean(data.recording_enabled),
  };
}
