"use client";

import { useCallback, useState } from "react";
import Link from "next/link";
import { Plus } from "lucide-react";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useAuthStore } from "@/store/auth-store";
import { createCampaign, listCampaigns, type Campaign } from "@/lib/api/services/campaigns";
import { ROUTES } from "@/lib/constants";
import { toast } from "@/hooks/use-toast";

export default function CampaignsPage() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const fetchCampaigns = useCallback((token: string) => listCampaigns(token), []);
  const { data, loading, error, refresh } = useAsyncQuery(fetchCampaigns);
  const [name, setName] = useState("");
  const [creating, setCreating] = useState(false);

  const handleCreate = async () => {
    if (!accessToken || !name.trim()) return;
    setCreating(true);
    try {
      await createCampaign(accessToken, { name: name.trim(), mode: "blended" });
      setName("");
      toast({ title: "Campaign created" });
      await refresh();
    } catch (err) {
      toast({
        title: "Could not create campaign",
        description: err instanceof Error ? err.message : "Try again",
        variant: "destructive",
      });
    } finally {
      setCreating(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Campaigns"
        description="Configure AI workforce campaigns for inbound and outbound resolution."
      />
      <Card className="mb-6">
        <CardHeader>
          <CardTitle>Create campaign</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3 md:flex-row md:items-end">
          <div className="flex-1 space-y-2">
            <Label htmlFor="campaign-name">Name</Label>
            <Input
              id="campaign-name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Support resolution campaign"
            />
          </div>
          <Button onClick={() => void handleCreate()} disabled={creating || !name.trim()}>
            <Plus className="mr-2 h-4 w-4" />
            Create
          </Button>
        </CardContent>
      </Card>

      {loading && <LoadingState message="Loading campaigns..." />}
      {error && !loading && <ErrorState message={error} onRetry={() => void refresh()} />}
      {!loading && !error && (data?.items.length ?? 0) === 0 && (
        <div className="rounded-lg border p-12 text-center text-sm text-muted-foreground">
          No campaigns yet. Create one to assign an AI agent, knowledge, and authorized tools.
        </div>
      )}
      {!loading && !error && (
        <div className="grid gap-4 md:grid-cols-2">
          {(data?.items ?? []).map((campaign: Campaign) => (
            <Link key={campaign.id} href={ROUTES.CAMPAIGN_DETAIL(campaign.id)}>
              <Card className="h-full transition-colors hover:bg-accent/40">
                <CardHeader className="flex flex-row items-center justify-between">
                  <CardTitle className="text-lg">{campaign.name}</CardTitle>
                  <Badge variant={campaign.status === "running" || campaign.status === "active" ? "success" : "secondary"}>
                    {campaign.status}
                  </Badge>
                </CardHeader>
                <CardContent className="text-sm text-muted-foreground">
                  <p>{campaign.description || "No description"}</p>
                  <p className="mt-2">
                    {campaign.campaignType || campaign.mode} · {campaign.language.toUpperCase()} · fallback{" "}
                    {campaign.fallbackEnabled ? "enabled" : "disabled"}
                  </p>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
