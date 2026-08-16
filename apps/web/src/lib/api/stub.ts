import { BackendNotImplementedError } from "./errors";

const STUB_PATTERN = /not yet implemented/i;

export function isStubResponse(data: unknown): data is { message: string } {
  if (typeof data !== "object" || data === null) return false;
  const record = data as Record<string, unknown>;
  return (
    typeof record.message === "string" &&
    STUB_PATTERN.test(record.message) &&
    !("access_token" in record) &&
    !("items" in record) &&
    !("id" in record)
  );
}

export function assertNotStub<T>(data: unknown): T {
  if (isStubResponse(data)) {
    throw new BackendNotImplementedError(data.message);
  }
  return data as T;
}
