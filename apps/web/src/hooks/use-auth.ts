"use client";

import { useCallback, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/store/auth-store";
import {
  fetchCurrentUser,
  loginRequest,
  logoutRequest,
  registerRequest,
  type LoginCredentials,
  type RegisterCredentials,
} from "@/lib/api/services/auth";
import type { User } from "@/types";
import { getCurrentTenant } from "@/lib/api/services/tenants";
import { BackendNotImplementedError, ApiError } from "@/lib/api/errors";
import { ROUTES } from "@/lib/constants";

export function useAuth() {
  const { user, tenant, accessToken, setAuth, clearAuth, isAuthenticated } = useAuthStore();
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const login = useCallback(
    async (credentials: LoginCredentials, redirectPath: string = ROUTES.DASHBOARD) => {
      setLoading(true);
      setError(null);
      try {
        const tokens = await loginRequest(credentials);
        let profile: User = {
          id: "",
          email: credentials.email,
          fullName: credentials.email.split("@")[0],
          role: "member",
          tenantId: "",
        };
        try {
          profile = await fetchCurrentUser(tokens.access_token);
        } catch {
          // Backend /users/me may not be implemented yet; proceed with minimal profile.
        }
        let tenantProfile = null;
        try {
          tenantProfile = await getCurrentTenant(tokens.access_token);
        } catch {
          // Backend /tenants/me may not be implemented yet.
        }
        setAuth(profile, tokens.access_token, tokens.refresh_token, tenantProfile);
        router.push(redirectPath);
      } catch (err) {
        const message =
          err instanceof BackendNotImplementedError
            ? "Authentication is not yet available. The backend login endpoint must be implemented."
            : err instanceof ApiError
              ? err.message
              : "Unable to sign in. Please try again.";
        setError(message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [router, setAuth]
  );

  const register = useCallback(
    async (credentials: RegisterCredentials) => {
      setLoading(true);
      setError(null);
      try {
        const tokens = await registerRequest(credentials);
        let profile: User = {
          id: "",
          email: credentials.email,
          fullName: credentials.fullName,
          role: "owner",
          tenantId: "",
        };
        try {
          profile = await fetchCurrentUser(tokens.access_token);
        } catch {
          // Optional profile fetch until backend implements /users/me.
        }
        setAuth(profile, tokens.access_token, tokens.refresh_token);
        router.push(ROUTES.DASHBOARD);
      } catch (err) {
        const message =
          err instanceof BackendNotImplementedError
            ? "Registration is not yet available. The backend register endpoint must be implemented."
            : err instanceof ApiError
              ? err.message
              : "Unable to create account. Please try again.";
        setError(message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [router, setAuth]
  );

  const logout = useCallback(async () => {
    setLoading(true);
    try {
      if (accessToken) {
        try {
          await logoutRequest(accessToken);
        } catch {
          // Clear local session even if backend logout is unavailable.
        }
      }
    } finally {
      clearAuth();
      setLoading(false);
      router.push(ROUTES.LOGIN);
    }
  }, [accessToken, clearAuth, router]);

  return {
    user,
    tenant,
    accessToken,
    loading,
    error,
    isAuthenticated: isAuthenticated(),
    login,
    register,
    logout,
    clearError: () => setError(null),
  };
}
