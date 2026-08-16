"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { FileText, RefreshCw, Trash2, Upload } from "lucide-react";
import { PageHeader } from "@/components/shared/page-header";
import { BackendPendingBanner, ErrorState } from "@/components/shared/status-states";
import { EmptyState } from "@/components/shared/empty-state";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { useAsyncQuery } from "@/hooks/use-async-query";
import { useAuthStore } from "@/store/auth-store";
import { deleteDocument, listDocuments, uploadDocument } from "@/lib/api/services/documents";
import { toast } from "@/hooks/use-toast";
import type { Document } from "@/types";

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function statusVariant(status: Document["status"]): "default" | "secondary" | "destructive" | "outline" {
  switch (status) {
    case "ready":
      return "default";
    case "processing":
    case "pending":
      return "secondary";
    case "failed":
      return "destructive";
    default:
      return "outline";
  }
}

function statusLabel(status: Document["status"]): string {
  switch (status) {
    case "pending":
      return "Pending";
    case "processing":
      return "Processing";
    case "ready":
      return "Ready";
    case "failed":
      return "Failed";
    default:
      return status;
  }
}

export default function KnowledgePage() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);

  const fetchDocuments = useCallback((token: string) => listDocuments(token), []);
  const { data, loading, error, backendPending, refresh } = useAsyncQuery(fetchDocuments);

  const hasProcessing = data?.some((doc) => doc.status === "pending" || doc.status === "processing");

  useEffect(() => {
    if (!hasProcessing || backendPending) return;
    const interval = setInterval(() => {
      void refresh();
    }, 4000);
    return () => clearInterval(interval);
  }, [hasProcessing, backendPending, refresh]);

  const handleUpload = async () => {
    const file = fileInputRef.current?.files?.[0];
    if (!file || !accessToken) return;

    setUploading(true);
    try {
      const doc = await uploadDocument(accessToken, file);
      toast({
        title: "Document uploaded",
        description: `"${doc.originalFilename}" is being processed for knowledge search.`,
      });
      if (fileInputRef.current) fileInputRef.current.value = "";
      await refresh();
    } catch (err) {
      toast({
        title: "Upload failed",
        description: err instanceof Error ? err.message : "Unable to upload document.",
        variant: "destructive",
      });
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (doc: Document) => {
    if (!accessToken) return;
    try {
      await deleteDocument(accessToken, doc.id);
      toast({ title: "Document deleted", description: `"${doc.originalFilename}" removed.` });
      await refresh();
    } catch (err) {
      toast({
        title: "Delete failed",
        description: err instanceof Error ? err.message : "Unable to delete document.",
        variant: "destructive",
      });
    }
  };

  return (
    <div>
      <PageHeader
        title="Knowledge Base"
        description="Upload documents for AI agents to search during conversations."
      />

      {backendPending && (
        <div className="mb-6">
          <BackendPendingBanner feature="Documents API" message={error ?? undefined} />
        </div>
      )}

      {error && !backendPending && (
        <div className="mb-6">
          <ErrorState message={error} onRetry={() => void refresh()} />
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Upload Documents</CardTitle>
            <CardDescription>
              Supported formats: PDF, TXT, Markdown, DOCX. Files are chunked, embedded, and indexed
              for tenant-scoped retrieval.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="document">Document</Label>
              <Input
                id="document"
                ref={fileInputRef}
                type="file"
                disabled={backendPending || uploading}
                accept=".pdf,.txt,.md,.docx,application/pdf,text/plain,text/markdown,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              />
            </div>
            <Button onClick={() => void handleUpload()} disabled={backendPending || uploading}>
              <Upload className="mr-2 h-4 w-4" />
              {uploading ? "Uploading..." : "Upload Document"}
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0">
            <div>
              <CardTitle>Knowledge Sources</CardTitle>
              <CardDescription>Processing status reflects actual backend state.</CardDescription>
            </div>
            <Button variant="ghost" size="icon" onClick={() => void refresh()} aria-label="Refresh">
              <RefreshCw className="h-4 w-4" />
            </Button>
          </CardHeader>
          <CardContent>
            {loading ? (
              <p className="text-sm text-muted-foreground">Loading documents...</p>
            ) : !data?.length ? (
              <EmptyState
                title="No knowledge sources"
                description="Upload a document to begin indexing. Status will show pending, then processing, then ready or failed."
              />
            ) : (
              <ul className="space-y-3">
                {data.map((doc) => (
                  <li
                    key={doc.id}
                    className="flex items-center justify-between rounded-lg border p-3"
                  >
                    <div className="flex items-start gap-3">
                      <FileText className="mt-0.5 h-5 w-5 text-muted-foreground" />
                      <div>
                        <p className="font-medium">{doc.originalFilename}</p>
                        <div className="mt-1 flex flex-wrap items-center gap-2">
                          <Badge variant={statusVariant(doc.status)}>{statusLabel(doc.status)}</Badge>
                          <span className="text-xs text-muted-foreground">
                            {formatBytes(doc.fileSizeBytes)}
                            {doc.chunkCount != null && doc.status === "ready"
                              ? ` · ${doc.chunkCount} chunks`
                              : ""}
                          </span>
                        </div>
                        {doc.processingError && (
                          <p className="mt-1 text-xs text-destructive">{doc.processingError}</p>
                        )}
                      </div>
                    </div>
                    {!backendPending && (
                      <Button
                        variant="ghost"
                        size="icon"
                        aria-label={`Delete ${doc.originalFilename}`}
                        onClick={() => void handleDelete(doc)}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
