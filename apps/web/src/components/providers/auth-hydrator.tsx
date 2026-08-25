"use client";

import { useEffect } from "react";
import { useAuthStore } from "@/store/auth-store";
import { getAuthCookie, setAuthCookie, clearAuthCookie } from "@/lib/auth-cookies";
import { fetchCurrentUser, restoreSessionFromCookie } from "@/lib/api/services/auth";
import { getCurrentTenant } from "@/lib/api/services/tenants";

export function AuthHydrator() {
  const user = useAuthStore((s) => s.user);
  const accessToken = useAuthStore((s) => s.accessToken);
  const restoreAttempted = useAuthStore((s) => s.restoreAttempted);
  const setAuth = useAuthStore((s) => s.setAuth);
  const markRestoreAttempted = useAuthStore((s) => s.markRestoreAttempted);

  useEffect(() => {
    if (user && !getAuthCookie()) {
      setAuthCookie();
    }
  }, [user]);

  useEffect(() => {
    if (restoreAttempted) return;
    if (accessToken) {
      markRestoreAttempted();
      return;
    }
    if (!getAuthCookie()) {
      markRestoreAttempted();
      return;
    }

    let cancelled = false;
    void (async () => {
      try {
        const tokens = await restoreSessionFromCookie();
        if (!tokens) {
          if (!cancelled) {
            clearAuthCookie();
            markRestoreAttempted();
          }
          return;
        }
        const persistedUser = useAuthStore.getState().user;
        let profile = persistedUser;
        try {
          profile = await fetchCurrentUser(tokens.access_token);
        } catch {
          if (!profile) {
            if (!cancelled) markRestoreAttempted();
            return;
          }
        }
        let tenantProfile = useAuthStore.getState().tenant;
        try {
          tenantProfile = await getCurrentTenant(tokens.access_token);
        } catch {
          // Keep persisted tenant when /tenants/me is unavailable.
        }
        if (!cancelled && profile) {
          setAuth(profile, tokens.access_token, tokens.refresh_token, tenantProfile);
        }
      } catch {
        if (!cancelled) clearAuthCookie();
      } finally {
        if (!cancelled) markRestoreAttempted();
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [accessToken, restoreAttempted, setAuth, markRestoreAttempted]);

  return null;
}
