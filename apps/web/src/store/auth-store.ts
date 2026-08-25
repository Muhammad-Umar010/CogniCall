import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Tenant, User } from "@/types";
import { clearAuthCookie, setAuthCookie } from "@/lib/auth-cookies";

interface AuthState {
  user: User | null;
  tenant: Tenant | null;
  accessToken: string | null;
  refreshToken: string | null;
  restoreAttempted: boolean;
  setAuth: (user: User, accessToken: string, refreshToken: string, tenant?: Tenant | null) => void;
  setUser: (user: User) => void;
  setTenant: (tenant: Tenant | null) => void;
  clearAuth: () => void;
  markRestoreAttempted: () => void;
  isAuthenticated: () => boolean;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      tenant: null,
      accessToken: null,
      refreshToken: null,
      restoreAttempted: false,
      setAuth: (user, accessToken, refreshToken, tenant = null) => {
        setAuthCookie();
        set({ user, accessToken, refreshToken, tenant, restoreAttempted: true });
      },
      setUser: (user) => set({ user }),
      setTenant: (tenant) => set({ tenant }),
      clearAuth: () => {
        clearAuthCookie();
        set({
          user: null,
          tenant: null,
          accessToken: null,
          refreshToken: null,
          restoreAttempted: true,
        });
      },
      markRestoreAttempted: () => set({ restoreAttempted: true }),
      isAuthenticated: () => !!get().user || !!get().accessToken,
    }),
    {
      name: "cognicall-auth-store",
      partialize: (state) => ({ user: state.user, tenant: state.tenant }),
    }
  )
);
