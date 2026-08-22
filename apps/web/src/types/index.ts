export interface User {
  id: string;
  email: string;
  fullName: string;
  role: "owner" | "admin" | "member";
  tenantId: string;
}

export interface Tenant {
  id: string;
  name: string;
  slug: string;
  plan: string;
}

export interface Agent {
  id: string;
  name: string;
  description?: string;
  voiceId?: string;
  phoneNumber?: string;
  status: "draft" | "active" | "paused" | "archived" | "pending_telephony";
  isActive: boolean;
  language?: string;
  greeting?: string;
  personality?: string;
  conversationStyle?: string;
  operatingConfig?: Record<string, unknown>;
  createdAt: string;
  updatedAt: string;
}

export interface Call {
  id: string;
  agentId: string;
  direction: "inbound" | "outbound";
  status:
    | "queued"
    | "initiating"
    | "initiated"
    | "ringing"
    | "in_progress"
    | "completed"
    | "failed"
    | "cancelled"
    | "voicemail"
    | "no_answer"
    | "disconnected";
  phoneNumber?: string;
  fromNumber?: string;
  toNumber?: string;
  provider?: string;
  providerCallId?: string;
  failureReason?: string;
  durationSeconds?: number;
  recordingUrl?: string;
  recordingStatus?: string;
  recordingSid?: string;
  conversationId?: string;
  startedAt?: string;
  endedAt?: string;
  queuedAt?: string;
  createdAt: string;
  disposition?: string;
  conversationState?: string;
  answeredBy?: string;
}

export interface SubscriptionPlan {
  id: string;
  name: string;
  priceCents: number;
  displayPrice: string;
  currency: string;
  interval: string;
  intervalCount: number;
  intervalLabel: string;
  features: string[];
  isTrial: boolean;
  usageUnlimited: boolean;
}

export interface Subscription {
  id?: string;
  subscriptionId: string;
  planId: string;
  planName: string;
  status: string;
  provider: string;
  amountCents: number;
  displayPrice: string;
  currency: string;
  billingInterval?: string;
  intervalCount?: number;
  intervalLabel?: string;
  usageUnlimited: boolean;
  trialStart?: string;
  trialEnd?: string;
  currentPeriodStart?: string;
  currentPeriodEnd?: string;
  cancelAtPeriodEnd: boolean;
  cancelledAt?: string;
  gracePeriodEnd?: string;
  paymentProviderConfigured: boolean;
  configurationRequired: boolean;
}

export interface ApiError {
  code: string;
  message: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
  pages: number;
}

export interface Document {
  id: string;
  filename: string;
  originalFilename: string;
  contentType: string;
  fileSizeBytes: number;
  status: "pending" | "processing" | "ready" | "failed";
  chunkCount?: number;
  processingError?: string;
  createdAt: string;
  updatedAt: string;
}

export interface CallIntelligence {
  callId: string;
  processingStatus: "pending" | "processing" | "completed" | "failed" | "skipped";
  processingError?: string;
  summary?: string;
  shortSummary?: string;
  outcome?: string;
  outcomeConfidence?: number;
  outcomeReason?: string;
  primaryIntent?: string;
  intentConfidence?: number;
  secondaryIntents?: string[];
  overallSentiment?: string;
  sentimentScore?: number;
  sentimentConfidence?: number;
  sentimentReason?: string;
  topics: {
    name: string;
    confidence?: number;
    referenceText?: string;
  }[];
  actionItems: {
    id: string;
    description: string;
    priority?: string;
    responsibleParty?: string;
    status: string;
  }[];
  agentPerformance?: {
    durationSeconds?: number;
    customerTurnCount?: number;
    agentTurnCount?: number;
    toolUsageCount?: number;
    knowledgeSearchCount?: number;
    escalationOccurred?: boolean;
    resolutionAchieved?: boolean;
    measured: Record<string, string | number | boolean | null>;
    evaluated: Record<string, string | null>;
  };
  quality?: {
    qualityScore?: number;
    dimensions: { name: string; score?: number; notes?: string }[];
    modelProvider?: string;
    modelName?: string;
    promptVersion?: string;
    generatedAt?: string;
  };
  handoff?: {
    requestedHuman?: boolean;
    handoffOccurred: boolean;
    factualHandoffStatus?: string;
    escalationIndicators: string[];
    source: string;
  };
  ragAnalysis?: Record<string, unknown>;
  modelProvider?: string;
  modelName?: string;
  promptVersion?: string;
  processingVersion?: string;
  generatedAt?: string;
  configurationRequired?: string[];
}

export interface IntelligenceAnalytics {
  resolutionRate: number;
  escalationRate: number;
  avgQualityScore: number | null;
  sentimentDistribution: Record<string, number>;
  topIntents: { intent: string; count: number }[];
  topTopics: { topic: string; count: number }[];
  completedIntelligenceCount: number;
}

export interface CrmIntegration {
  id?: string;
  provider: string;
  name: string;
  status: string;
  isConnected: boolean;
  configurationRequired: boolean;
  providerAccountId?: string;
  connectedAt?: string;
  createContactIfMissing: boolean;
}

export interface CrmContact {
  phoneNumber?: string;
  externalContactId?: string;
  externalContactType?: string;
  displayName?: string;
  source?: string;
}

export interface CrmSyncJob {
  id?: string;
  provider: string;
  status: string;
  attempts: number;
  errorMessage?: string;
  providerObjectId?: string;
  startedAt?: string;
  completedAt?: string;
  contact?: CrmContact;
}

export interface CallCrm {
  callId: string;
  connectedProviders: string[];
  jobs: CrmSyncJob[];
}
