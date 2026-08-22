"use client";

import { useCallback, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, LoadingState } from "@/components/shared/status-states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useAuthStore } from "@/store/auth-store";
import { toast } from "@/hooks/use-toast";
import { listAgents } from "@/lib/api/services/agents";
import { listDocuments } from "@/lib/api/services/documents";
import {
  assignCampaignAgent,
  assignCampaignKnowledge,
  createCampaignContact,
  importCampaignContacts,
  getCampaign,
  getCampaignAnalytics,
  getCampaignLive,
  listAgentTools,
  listCampaignContacts,
  listCampaignKnowledge,
  scheduleCampaign,
  setAgentTool,
  setCampaignStatus,
  updateCampaign,
} from "@/lib/api/services/campaigns";
import { ROUTES } from "@/lib/constants";

export default function CampaignDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const accessToken = useAuthStore((s) => s.accessToken);
  const [phone, setPhone] = useState("");
  const [contactName, setContactName] = useState("");

  const fetchDetail = useCallback(
    async (token: string) => {
      const [campaign, analytics, contacts, knowledge, agents, live] = await Promise.all([
        getCampaign(token, id),
        getCampaignAnalytics(token, id),
        listCampaignContacts(token, id),
        listCampaignKnowledge(token, id),
        listAgents(token),
        getCampaignLive(token, id).catch(() => null),
      ]);
      const agentId = campaign.agentId ?? agents.items[0]?.id;
      const tools = agentId ? await listAgentTools(token, agentId) : [];
      return { campaign, analytics, contacts, knowledge, agents, tools, agentId, live };
    },
    [id]
  );
  const { data, loading, error, refresh } = useAsyncQuery(fetchDetail);

  const run = async (label: string, fn: () => Promise<unknown>) => {
    try {
      await fn();
      toast({ title: label });
      await refresh();
    } catch (err) {
      toast({
        title: label,
        description: err instanceof Error ? err.message : "Failed",
        variant: "destructive",
      });
    }
  };

  if (loading) return <LoadingState message="Loading campaign..." />;
  if (error || !data) return <ErrorState message={error ?? "Not found"} onRetry={() => void refresh()} />;

  const { campaign, analytics, contacts, knowledge, agents, tools, agentId, live } = data;

  return (
    <div>
      <PageHeader
        title={campaign.name}
        description="Overview, agent, knowledge, tools, contacts, analytics, and settings."
        action={
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" asChild>
              <Link href={ROUTES.CAMPAIGN_PERFORMANCE(id)}>Performance</Link>
            </Button>
            <Button variant="outline" onClick={() => void run("Ready", () => setCampaignStatus(accessToken!, id, "ready"))}>
              Ready
            </Button>
            <Button onClick={() => void run("Started", () => setCampaignStatus(accessToken!, id, "start"))}>
              Start
            </Button>
            <Button variant="outline" onClick={() => void run("Paused", () => setCampaignStatus(accessToken!, id, "pause"))}>
              Pause
            </Button>
            <Button variant="outline" onClick={() => void run("Resumed", () => setCampaignStatus(accessToken!, id, "resume"))}>
              Resume
            </Button>
            <Button
              variant="outline"
              onClick={() =>
                void run("Scheduled", () =>
                  scheduleCampaign(accessToken!, id, new Date(Date.now() + 3600_000).toISOString())
                )
              }
            >
              Schedule
            </Button>
            <Button variant="outline" onClick={() => void run("Archived", () => setCampaignStatus(accessToken!, id, "archive"))}>
              Archive
            </Button>
          </div>
        }
      />
      <div className="mb-4 flex gap-2">
        <Badge variant={campaign.status === "running" || campaign.status === "active" ? "success" : "secondary"}>
          {campaign.status}
        </Badge>
        <Badge variant="outline">{campaign.campaignType || campaign.mode}</Badge>
        <Badge variant={campaign.fallbackEnabled ? "destructive" : "outline"}>
          Human fallback {campaign.fallbackEnabled ? "on" : "off"}
        </Badge>
      </div>
      <Tabs defaultValue="overview">
        <TabsList className="flex flex-wrap">
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="agent">Agent</TabsTrigger>
          <TabsTrigger value="knowledge">Knowledge</TabsTrigger>
          <TabsTrigger value="tools">Tools</TabsTrigger>
          <TabsTrigger value="contacts">Contacts</TabsTrigger>
          <TabsTrigger value="analytics">Analytics</TabsTrigger>
          <TabsTrigger value="settings">Settings</TabsTrigger>
        </TabsList>
        <TabsContent value="overview">
          <Card>
            <CardHeader>
              <CardTitle>Autonomous resolution</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-4 md:grid-cols-4">
              <div>
                <p className="text-sm text-muted-foreground">ARR</p>
                <p className="text-2xl font-bold">{analytics.autonomousResolutionRate}%</p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Resolved</p>
                <p className="text-2xl font-bold">{analytics.autonomouslyResolved}</p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Active calls</p>
                <p className="text-2xl font-bold">{live?.activeCalls ?? analytics.activeCalls ?? 0}</p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Answer rate</p>
                <p className="text-2xl font-bold">{analytics.answerRate ?? 0}%</p>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
        <TabsContent value="agent">
          <Card>
            <CardHeader>
              <CardTitle>Assign AI agent</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {(agents.items ?? []).map((agent) => (
                <div key={agent.id} className="flex items-center justify-between rounded-md border p-3">
                  <div>
                    <p className="font-medium">{agent.name}</p>
                    <p className="text-sm text-muted-foreground">{agent.status}</p>
                  </div>
                  <Button
                    variant={campaign.agentId === agent.id ? "secondary" : "outline"}
                    onClick={() =>
                      void run("Agent assigned", () => assignCampaignAgent(accessToken!, id, agent.id))
                    }
                  >
                    {campaign.agentId === agent.id ? "Primary" : "Assign"}
                  </Button>
                </div>
              ))}
              {(agents.items ?? []).length === 0 && (
                <p className="text-sm text-muted-foreground">Create an agent first.</p>
              )}
            </CardContent>
          </Card>
        </TabsContent>
        <TabsContent value="knowledge">
          <KnowledgeTab
            campaignId={id}
            linked={knowledge}
            token={accessToken}
            onAssigned={() => void refresh()}
          />
        </TabsContent>
        <TabsContent value="tools">
          <Card>
            <CardHeader>
              <CardTitle>Authorized tools</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {!agentId && <p className="text-sm text-muted-foreground">Assign an agent to manage tools.</p>}
              {tools.map((tool) => (
                <div key={tool.toolId} className="flex items-center justify-between rounded-md border p-3">
                  <div>
                    <p className="font-medium">{tool.name}</p>
                    <p className="text-sm text-muted-foreground">{tool.description}</p>
                  </div>
                  <Switch
                    checked={tool.enabled}
                    onCheckedChange={(enabled) =>
                      void run("Tool updated", () => setAgentTool(accessToken!, agentId!, tool.toolId, enabled))
                    }
                  />
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>
        <TabsContent value="contacts">
          <Card>
            <CardHeader>
              <CardTitle>Campaign contacts</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex gap-2">
                <Input placeholder="Name" value={contactName} onChange={(e) => setContactName(e.target.value)} />
                <Input placeholder="Phone" value={phone} onChange={(e) => setPhone(e.target.value)} />
                <Button
                  onClick={() =>
                    void run("Contact added", () =>
                      createCampaignContact(accessToken!, id, { name: contactName, phoneNumber: phone })
                    )
                  }
                >
                  Add
                </Button>
                <Input
                  type="file"
                  accept=".csv,text/csv"
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    if (!file || !accessToken) return;
                    void run("Contacts imported", () => importCampaignContacts(accessToken, id, file));
                  }}
                />
              </div>
              {(contacts.items ?? []).length === 0 && (
                <p className="text-sm text-muted-foreground">No contacts yet.</p>
              )}
              {(contacts.items ?? []).map((contact) => (
                <div key={contact.id} className="flex justify-between rounded-md border p-3 text-sm">
                  <span>{contact.name || "Unnamed"}</span>
                  <span className="text-muted-foreground">{contact.phoneNumber}</span>
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>
        <TabsContent value="analytics">
          <Card>
            <CardContent className="pt-6 text-sm text-muted-foreground">
              Autonomous Resolution Rate uses verified autonomously_resolved outcomes only.
              Exceptional fallback is not counted as autonomous resolution.
              Eligible completed calls: {analytics.eligibleCompletedCalls}. Knowledge documents:{" "}
              {analytics.knowledgeDocumentCount}. Contacts: {analytics.contactCount}.
            </CardContent>
          </Card>
        </TabsContent>
        <TabsContent value="settings">
          <Card>
            <CardHeader>
              <CardTitle>Exceptional human fallback</CardTitle>
            </CardHeader>
            <CardContent className="flex items-center justify-between">
              <div>
                <Label>Enable only as an optional safety mechanism</Label>
                <p className="text-sm text-muted-foreground">
                  Off by default. The AI will not transfer because it is uncertain.
                </p>
              </div>
              <Switch
                checked={campaign.fallbackEnabled}
                onCheckedChange={(fallbackEnabled) =>
                  void run("Settings saved", () => updateCampaign(accessToken!, id, { fallbackEnabled }))
                }
              />
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}

function KnowledgeTab({
  campaignId,
  linked,
  token,
  onAssigned,
}: {
  campaignId: string;
  linked: Array<Record<string, unknown>>;
  token: string | null;
  onAssigned: () => void;
}) {
  const fetchDocs = useCallback((auth: string) => listDocuments(auth), []);
  const { data, loading } = useAsyncQuery(fetchDocs);
  const linkedIds = new Set(linked.map((item) => String(item.document_id)));

  return (
    <Card>
      <CardHeader>
        <CardTitle>Assigned knowledge</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {loading && <p className="text-sm text-muted-foreground">Loading documents...</p>}
        {(data ?? []).map((doc) => (
          <div key={doc.id} className="flex items-center justify-between rounded-md border p-3">
            <span>{doc.originalFilename || doc.filename}</span>
            <Button
              variant={linkedIds.has(doc.id) ? "secondary" : "outline"}
              onClick={() => {
                if (!token) return;
                void assignCampaignKnowledge(token, campaignId, doc.id).then(onAssigned);
              }}
            >
              {linkedIds.has(doc.id) ? "Assigned" : "Assign"}
            </Button>
          </div>
        ))}
        {(data ?? []).length === 0 && (
          <p className="text-sm text-muted-foreground">Upload knowledge documents first.</p>
        )}
      </CardContent>
    </Card>
  );
}
