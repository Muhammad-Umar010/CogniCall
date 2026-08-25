import { AUTH_COOKIE } from "@/lib/auth-cookies";
import { useAuthStore } from "@/store/auth-store";
import type { Tenant, User } from "@/types";

const user: User = {
  id: "user-1",
  email: "ada@example.com",
  fullName: "Ada",
  role: "owner",
  tenantId: "tenant-1",
};

const tenant: Tenant = {
  id: "tenant-1",
  name: "Ada Org",
  slug: "ada-org",
  plan: "free_trial",
};

describe("Phase 21 frontend auth storage", () => {
  it("persists only user and tenant, never JWT tokens", () => {
    const partialize = useAuthStore.persist.getOptions().partialize;
    expect(partialize).toBeDefined();
    const persisted = partialize!({
      user,
      tenant,
      accessToken: "secret-access-token",
      refreshToken: "secret-refresh-token",
      restoreAttempted: true,
      setAuth: () => undefined,
      setUser: () => undefined,
      setTenant: () => undefined,
      clearAuth: () => undefined,
      markRestoreAttempted: () => undefined,
      isAuthenticated: () => true,
    });
    expect(persisted).toEqual({ user, tenant });
    expect(JSON.stringify(persisted)).not.toContain("secret-access-token");
    expect(JSON.stringify(persisted)).not.toContain("secret-refresh-token");
  });

  it("uses a non-JWT session flag cookie for middleware", () => {
    expect(AUTH_COOKIE).toBe("cognicall-auth");
  });
});
