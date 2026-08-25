import { parseApiError } from "./api/errors";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface RequestOptions extends RequestInit {
  token?: string;
  _retry?: boolean;
}

class ApiClient {
  private baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl;
  }

  private async request<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
    const { token, headers: customHeaders, _retry, ...rest } = options;

    const headers: HeadersInit = {
      "Content-Type": "application/json",
      ...customHeaders,
    };

    if (token) {
      (headers as Record<string, string>)["Authorization"] = `Bearer ${token}`;
    }
    (headers as Record<string, string>)["X-Request-ID"] = crypto.randomUUID();

    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      headers,
      credentials: "include",
      ...rest,
    });

    if (response.status === 204) {
      return undefined as T;
    }

    const body = await response.json().catch(() => null);

    if (!response.ok) {
      if (response.status === 401 && !endpoint.includes("/auth/") && !_retry) {
        const retried = await this.retryAfterRefresh<T>(endpoint, options);
        if (retried !== undefined) {
          return retried;
        }
      }
      throw parseApiError(response.status, body);
    }

    return body as T;
  }

  private async retryAfterRefresh<T>(endpoint: string, options: RequestOptions): Promise<T | undefined> {
    try {
      const { useAuthStore } = await import("@/store/auth-store");
      const refreshToken = useAuthStore.getState().refreshToken;
      const refreshed = await fetch(`${this.baseUrl}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify(refreshToken ? { refresh_token: refreshToken } : {}),
      });
      if (!refreshed.ok) return undefined;
      const tokens = (await refreshed.json()) as { access_token: string; refresh_token: string };
      const state = useAuthStore.getState();
      if (state.user) {
        state.setAuth(state.user, tokens.access_token, tokens.refresh_token, state.tenant);
      } else {
        useAuthStore.setState({
          accessToken: tokens.access_token,
          refreshToken: tokens.refresh_token,
        });
      }
      return this.request<T>(endpoint, { ...options, token: tokens.access_token, _retry: true });
    } catch {
      return undefined;
    }
  }

  get<T>(endpoint: string, options?: RequestOptions) {
    return this.request<T>(endpoint, { ...options, method: "GET" });
  }

  post<T>(endpoint: string, body?: unknown, options?: RequestOptions) {
    return this.request<T>(endpoint, {
      ...options,
      method: "POST",
      body: body ? JSON.stringify(body) : undefined,
    });
  }

  put<T>(endpoint: string, body?: unknown, options?: RequestOptions) {
    return this.request<T>(endpoint, {
      ...options,
      method: "PUT",
      body: body ? JSON.stringify(body) : undefined,
    });
  }

  delete<T>(endpoint: string, options?: RequestOptions) {
    return this.request<T>(endpoint, { ...options, method: "DELETE" });
  }
}

export const api = new ApiClient(`${API_URL}/api/v1`);
