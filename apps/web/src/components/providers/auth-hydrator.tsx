"use client";

import { useEffect } from "react";
import { useAuthStore } from "@/store/auth-store";
import { getAuthCookie, setAuthCookie } from "@/lib/auth-cookies";

export function AuthHydrator() {
  const user = useAuthStore((s) => s.user);

  useEffect(() => {
    if (user && !getAuthCookie()) {
      setAuthCookie();
    }
  }, [user]);

  return null;
}
