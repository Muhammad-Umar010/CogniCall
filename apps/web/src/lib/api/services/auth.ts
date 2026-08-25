import { API_ENDPOINTS } from "@cognicall/shared";
import { api } from "@/lib/api-client";
import { assertNotStub } from "@/lib/api/stub";
import { toSnakePayload, toUser } from "@/lib/api/transform";
import type { User } from "@/types";
export interface LoginCredentials {
  email: string;
  password: string;
}

export interface RegisterCredentials {
  email: string;
  password: string;
  fullName: string;
  organizationName?: string;
}

interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type?: string;
}

export async function loginRequest(credentials: LoginCredentials): Promise<TokenResponse> {
  const data = await api.post<TokenResponse | { message: string }>(
    API_ENDPOINTS.AUTH.LOGIN,
    credentials
  );
  return assertNotStub<TokenResponse>(data);
}

export async function registerRequest(credentials: RegisterCredentials): Promise<TokenResponse> {
  const data = await api.post<TokenResponse | { message: string }>(
    API_ENDPOINTS.AUTH.REGISTER,
    toSnakePayload({
      email: credentials.email,
      password: credentials.password,
      fullName: credentials.fullName,
      organizationName: credentials.organizationName,
    })
  );
  return assertNotStub<TokenResponse>(data);
}

export async function logoutRequest(token: string): Promise<void> {
  const data = await api.post<{ message?: string }>(API_ENDPOINTS.AUTH.LOGOUT, undefined, { token });
  if (typeof data === "object" && data !== null && "message" in data) {
    assertNotStub(data);
  }
}

export async function fetchCurrentUser(token: string): Promise<User> {
  const data = await api.get<Record<string, unknown> | { message: string }>("/users/me", { token });
  return toUser(assertNotStub<Record<string, unknown>>(data));
}

export async function refreshTokenRequest(refreshToken: string): Promise<TokenResponse> {
  const data = await api.post<TokenResponse | { message: string }>(API_ENDPOINTS.AUTH.REFRESH, {
    refresh_token: refreshToken,
  });
  return assertNotStub<TokenResponse>(data);
}

export async function restoreSessionFromCookie(): Promise<TokenResponse | null> {
  try {
    const data = await api.post<TokenResponse | { message: string }>(API_ENDPOINTS.AUTH.REFRESH, {});
    return assertNotStub<TokenResponse>(data);
  } catch {
    return null;
  }
}

export async function updateCurrentUser(
  token: string,
  payload: { fullName?: string; email?: string }
): Promise<User> {
  const data = await api.put<Record<string, unknown> | { message: string }>(
    "/users/me",
    toSnakePayload(payload),
    { token }
  );
  return toUser(assertNotStub<Record<string, unknown>>(data));
}
