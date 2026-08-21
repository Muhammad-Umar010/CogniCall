import { fireEvent, render, screen } from "@testing-library/react";
import { CallCrmPanel } from "@/components/features/crm/call-crm-panel";
import { CrmProviderCard } from "@/components/features/crm/crm-provider-card";
import type { CallCrm, CrmIntegration } from "@/types";

const hubspotDisconnected: CrmIntegration = {
  provider: "hubspot",
  name: "HubSpot",
  status: "disconnected",
  isConnected: false,
  configurationRequired: false,
  createContactIfMissing: true,
};

const hubspotConnected: CrmIntegration = {
  ...hubspotDisconnected,
  status: "connected",
  isConnected: true,
  connectedAt: "2026-08-01T00:00:00Z",
  providerAccountId: "123",
};

const salesforceConfigRequired: CrmIntegration = {
  provider: "salesforce",
  name: "Salesforce",
  status: "disconnected",
  isConnected: false,
  configurationRequired: true,
  createContactIfMissing: true,
};

const completedCrm: CallCrm = {
  callId: "call-1",
  connectedProviders: ["hubspot"],
  jobs: [
    {
      id: "job-1",
      provider: "hubspot",
      status: "completed",
      attempts: 1,
      completedAt: "2026-08-01T00:00:00Z",
      contact: {
        phoneNumber: "+15551234567",
        externalContactId: "hs-99",
        externalContactType: "contact",
        displayName: "Ada Lovelace",
      },
    },
  ],
};

const failedCrm: CallCrm = {
  callId: "call-1",
  connectedProviders: ["hubspot"],
  jobs: [
    {
      id: "job-2",
      provider: "hubspot",
      status: "failed",
      attempts: 2,
      errorMessage: "CRM provider synchronization failed",
    },
  ],
};

describe("CrmProviderCard", () => {
  it("shows HubSpot disconnected with Connect", () => {
    render(<CrmProviderCard integration={hubspotDisconnected} />);
    expect(screen.getByText("HubSpot")).toBeInTheDocument();
    expect(screen.getByText("Disconnected")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Connect" })).toBeInTheDocument();
  });

  it("shows HubSpot connected with Disconnect and last connected time", () => {
    render(<CrmProviderCard integration={hubspotConnected} />);
    expect(screen.getByText("Connected")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Disconnect" })).toBeInTheDocument();
    expect(screen.getByText(/Account 123/)).toBeInTheDocument();
  });

  it("shows Salesforce configuration-required state", () => {
    render(<CrmProviderCard integration={salesforceConfigRequired} />);
    expect(screen.getByText("Salesforce")).toBeInTheDocument();
    expect(screen.getByText("Configuration required")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Connect" })).toBeDisabled();
  });
});

describe("CallCrmPanel", () => {
  it("shows matched contact, sync status, and Sync Now", () => {
    const onSync = jest.fn();
    render(<CallCrmPanel crm={completedCrm} onSync={onSync} />);
    expect(screen.getByText("Ada Lovelace (contact) · +15551234567")).toBeInTheDocument();
    expect(screen.getByText("hubspot: completed")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Sync Now" }));
    expect(onSync).toHaveBeenCalled();
  });

  it("shows sync failure", () => {
    render(<CallCrmPanel crm={failedCrm} onSync={() => undefined} />);
    expect(screen.getByText("hubspot: failed")).toBeInTheDocument();
    expect(screen.getByText("CRM provider synchronization failed")).toBeInTheDocument();
  });

  it("disables Sync Now when no CRM is connected", () => {
    render(
      <CallCrmPanel
        crm={{ callId: "call-1", connectedProviders: [], jobs: [] }}
        onSync={() => undefined}
      />
    );
    expect(screen.getByText("No CRM connected.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sync Now" })).toBeDisabled();
  });
});
