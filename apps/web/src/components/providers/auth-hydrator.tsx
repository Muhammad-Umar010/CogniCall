"use client";

import { useEffect } from "react";
import { useAuthStore } from "@/store/auth-store";
import { getAuthCookie, setAuthCookie } from "@/lib/auth-cookies";

export function AuthHydrator() {
  const accessToken = useAuthStore((s) => s.accessToken);

  useEffect(() => {
    if (accessToken && !getAuthCookie()) {
      setAuthCookie(accessToken);
    }
  }, [accessToken]);

  return null;
}
