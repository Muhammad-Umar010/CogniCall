"use client";

import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/shared/page-header";
import {
  BackendPendingBanner,
  LoadingState,
} from "@/components/shared/status-states";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/hooks/use-auth";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useAuthStore } from "@/store/auth-store";
import {
  getCurrentTenant,
  inviteTenantMember,
  listTenantMembers,
  updateCurrentTenant,
  updateCurrentUserProfile,
  type TenantMember,
} from "@/lib/api/services/tenants";
import { ApiError } from "@/lib/api/errors";
import { ROLE_LABELS } from "@/lib/constants";
import { toast } from "@/hooks/use-toast";

export default function SettingsPage() {
  const { user, tenant, logout } = useAuth();
  const [profileLoading, setProfileLoading] = useState(false);
  const [orgLoading, setOrgLoading] = useState(false);
  const [inviteLoading, setInviteLoading] = useState(false);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [orgName, setOrgName] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("member");
  const [emailNotifications, setEmailNotifications] = useState(true);
  const [callAlerts, setCallAlerts] = useState(true);

  useEffect(() => {
    if (user) {
      setFullName(user.fullName);
      setEmail(user.email);
    }
  }, [user]);

  useEffect(() => {
    if (tenant) setOrgName(tenant.name);
  }, [tenant]);

  const fetchMembers = useCallback((token: string) => listTenantMembers(token), []);
  const {
    data: members,
    loading: membersLoading,
    error: membersError,
    backendPending: membersPending,
    refresh: refreshMembers,
  } = useAsyncQuery(fetchMembers);

  const fetchTenant = useCallback((token: string) => getCurrentTenant(token), []);
  const {
    data: tenantData,
    backendPending: tenantPending,
    error: tenantError,
  } = useAsyncQuery(fetchTenant);

  useEffect(() => {
    if (tenantData?.name) setOrgName(tenantData.name);
  }, [tenantData?.name]);

  const handleProfileSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const token = useAuthStore.getState().accessToken;
    if (!token) return;
    setProfileLoading(true);
    try {
      const updated = await updateCurrentUserProfile(token, { fullName, email });
      useAuthStore.getState().setUser(updated);
      toast({ title: "Profile updated" });
    } catch (err) {
      toast({
        title: "Update failed",
        description: err instanceof ApiError ? err.message : "Please try again.",
        variant: "destructive",
      });
    } finally {
      setProfileLoading(false);
    }
  };

  const handleOrgSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const token = useAuthStore.getState().accessToken;
    if (!token) return;
    setOrgLoading(true);
    try {
      const updated = await updateCurrentTenant(token, orgName);
      useAuthStore.getState().setTenant(updated);
      toast({ title: "Organization updated" });
    } catch (err) {
      toast({
        title: "Update failed",
        description: err instanceof ApiError ? err.message : "Please try again.",
        variant: "destructive",
      });
    } finally {
      setOrgLoading(false);
    }
  };

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    const token = useAuthStore.getState().accessToken;
    if (!token) return;
    setInviteLoading(true);
    try {
      await inviteTenantMember(token, { email: inviteEmail, role: inviteRole });
      toast({ title: "Invitation sent", description: `Invited ${inviteEmail}` });
      setInviteEmail("");
      await refreshMembers();
    } catch (err) {
      toast({
        title: "Invite failed",
        description: err instanceof ApiError ? err.message : "Please try again.",
        variant: "destructive",
      });
    } finally {
      setInviteLoading(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Settings"
        description="Manage your organization and account preferences."
      />

      <Tabs defaultValue="profile" className="space-y-6">
        <TabsList>
          <TabsTrigger value="profile">Profile</TabsTrigger>
          <TabsTrigger value="organization">Organization</TabsTrigger>
          <TabsTrigger value="team">Team</TabsTrigger>
          <TabsTrigger value="security">Security</TabsTrigger>
          <TabsTrigger value="notifications">Notifications</TabsTrigger>
        </TabsList>

        <TabsContent value="profile">
          <ProfileTab
            fullName={fullName}
            email={email}
            onFullNameChange={setFullName}
            onEmailChange={setEmail}
            loading={profileLoading}
            onSave={handleProfileSave}
          />
        </TabsContent>

        <TabsContent value="organization">
          {tenantPending && (
            <div className="mb-4">
              <BackendPendingBanner
                feature="Organization settings"
                message={tenantError ?? undefined}
              />
            </div>
          )}
          <OrganizationTab
            orgName={orgName}
            onOrgNameChange={setOrgName}
            loading={orgLoading}
            disabled={tenantPending}
            onSave={handleOrgSave}
          />
        </TabsContent>

        <TabsContent value="team">
          {membersPending && (
            <div className="mb-4">
              <BackendPendingBanner feature="Team management" message={membersError ?? undefined} />
            </div>
          )}
          <TeamTab
            members={members ?? []}
            loading={membersLoading}
            inviteEmail={inviteEmail}
            inviteRole={inviteRole}
            onInviteEmailChange={setInviteEmail}
            onInviteRoleChange={setInviteRole}
            inviteLoading={inviteLoading}
            disabled={membersPending}
            onInvite={handleInvite}
          />
        </TabsContent>

        <TabsContent value="security">
          <SecurityTab onLogout={() => void logout()} />
        </TabsContent>

        <TabsContent value="notifications">
          <NotificationsTab
            emailNotifications={emailNotifications}
            callAlerts={callAlerts}
            onEmailNotificationsChange={setEmailNotifications}
            onCallAlertsChange={setCallAlerts}
          />
        </TabsContent>
      </Tabs>
    </div>
  );
}

function ProfileTab({
  fullName,
  email,
  onFullNameChange,
  onEmailChange,
  loading,
  onSave,
}: {
  fullName: string;
  email: string;
  onFullNameChange: (v: string) => void;
  onEmailChange: (v: string) => void;
  loading: boolean;
  onSave: (e: React.FormEvent) => void;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Profile</CardTitle>
        <CardDescription>Update your personal information.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSave} className="max-w-md space-y-4">
          <div className="space-y-2">
            <Label htmlFor="fullName">Full Name</Label>
            <Input id="fullName" value={fullName} onChange={(e) => onFullNameChange(e.target.value)} />
          </div>
          <div className="space-y-2">
            <Label htmlFor="email">Email</Label>
            <Input id="email" type="email" value={email} onChange={(e) => onEmailChange(e.target.value)} />
          </div>
          <Button type="submit" disabled={loading}>
            {loading ? "Saving..." : "Save Changes"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

function OrganizationTab({
  orgName,
  onOrgNameChange,
  loading,
  disabled,
  onSave,
}: {
  orgName: string;
  onOrgNameChange: (v: string) => void;
  loading: boolean;
  disabled?: boolean;
  onSave: (e: React.FormEvent) => void;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Organization</CardTitle>
        <CardDescription>Manage your organization details.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSave} className="max-w-md space-y-4">
          <div className="space-y-2">
            <Label htmlFor="orgName">Organization Name</Label>
            <Input
              id="orgName"
              value={orgName}
              onChange={(e) => onOrgNameChange(e.target.value)}
              disabled={disabled}
            />
          </div>
          <Button type="submit" disabled={loading || disabled}>
            {loading ? "Saving..." : "Save Changes"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

function TeamTab({
  members,
  loading,
  inviteEmail,
  inviteRole,
  onInviteEmailChange,
  onInviteRoleChange,
  inviteLoading,
  disabled,
  onInvite,
}: {
  members: TenantMember[];
  loading: boolean;
  inviteEmail: string;
  inviteRole: string;
  onInviteEmailChange: (v: string) => void;
  onInviteRoleChange: (v: string) => void;
  inviteLoading: boolean;
  disabled?: boolean;
  onInvite: (e: React.FormEvent) => void;
}) {
  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Invite Member</CardTitle>
          <CardDescription>Add team members to your organization.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={onInvite} className="flex flex-wrap gap-4">
            <div className="min-w-[200px] flex-1 space-y-2">
              <Label htmlFor="inviteEmail">Email</Label>
              <Input
                id="inviteEmail"
                type="email"
                value={inviteEmail}
                onChange={(e) => onInviteEmailChange(e.target.value)}
                disabled={disabled}
                required
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="inviteRole">Role</Label>
              <select
                id="inviteRole"
                value={inviteRole}
                onChange={(e) => onInviteRoleChange(e.target.value)}
                disabled={disabled}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              >
                <option value="member">Member</option>
                <option value="admin">Admin</option>
              </select>
            </div>
            <div className="flex items-end">
              <Button type="submit" disabled={inviteLoading || disabled}>
                {inviteLoading ? "Sending..." : "Send Invite"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Team Members</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <LoadingState message="Loading team..." />
          ) : members.length === 0 ? (
            <p className="text-sm text-muted-foreground">No team members yet.</p>
          ) : (
            <div className="divide-y">
              {members.map((member) => (
                <div key={member.id} className="flex items-center justify-between py-3">
                  <div>
                    <p className="font-medium">{member.fullName || member.email}</p>
                    <p className="text-sm text-muted-foreground">{member.email}</p>
                  </div>
                  <span className="text-sm text-muted-foreground">
                    {ROLE_LABELS[member.role] ?? member.role}
                  </span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function SecurityTab({ onLogout }: { onLogout: () => void }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Security</CardTitle>
        <CardDescription>Manage your account security settings.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-sm text-muted-foreground">
          Password changes require the backend reset-password flow once implemented.
        </p>
        <Button variant="destructive" onClick={onLogout}>
          Sign Out
        </Button>
      </CardContent>
    </Card>
  );
}

function NotificationsTab({
  emailNotifications,
  callAlerts,
  onEmailNotificationsChange,
  onCallAlertsChange,
}: {
  emailNotifications: boolean;
  callAlerts: boolean;
  onEmailNotificationsChange: (v: boolean) => void;
  onCallAlertsChange: (v: boolean) => void;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Notifications</CardTitle>
        <CardDescription>
          Configure how you receive alerts. Preferences are stored locally until a backend API is
          available.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <p className="font-medium">Email notifications</p>
            <p className="text-sm text-muted-foreground">Receive weekly summaries and updates</p>
          </div>
          <Switch checked={emailNotifications} onCheckedChange={onEmailNotificationsChange} />
        </div>
        <div className="flex items-center justify-between">
          <div>
            <p className="font-medium">Call alerts</p>
            <p className="text-sm text-muted-foreground">
              Get notified when calls fail or need attention
            </p>
          </div>
          <Switch checked={callAlerts} onCheckedChange={onCallAlertsChange} />
        </div>
      </CardContent>
    </Card>
  );
}
