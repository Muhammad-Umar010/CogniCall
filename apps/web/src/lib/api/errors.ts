export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public code?: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export class BackendNotImplementedError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "BackendNotImplementedError";
  }
}

export function parseApiError(status: number, body: unknown): ApiError {
  if (typeof body === "object" && body !== null) {
    const record = body as Record<string, unknown>;
    const message =
      (typeof record.message === "string" && record.message) ||
      (typeof record.detail === "string" && record.detail) ||
      `Request failed with status ${status}`;
    const code = typeof record.code === "string" ? record.code : undefined;
    return new ApiError(message, status, code);
  }
  return new ApiError(`Request failed with status ${status}`, status);
}
