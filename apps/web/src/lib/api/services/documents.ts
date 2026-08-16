import { assertNotStub } from "@/lib/api/stub";
import type { Document } from "@/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const BASE = `${API_URL}/api/v1/documents`;

function toDocument(raw: Record<string, unknown>): Document {
  return {
    id: String(raw.id),
    filename: String(raw.filename ?? ""),
    originalFilename: String(raw.original_filename ?? raw.originalFilename ?? ""),
    contentType: String(raw.content_type ?? raw.contentType ?? ""),
    fileSizeBytes: Number(raw.file_size_bytes ?? raw.fileSizeBytes ?? 0),
    status: (raw.status as Document["status"]) ?? "pending",
    chunkCount: raw.chunk_count != null ? Number(raw.chunk_count) : undefined,
    processingError: raw.processing_error ? String(raw.processing_error) : undefined,
    createdAt: String(raw.created_at ?? raw.createdAt ?? ""),
    updatedAt: String(raw.updated_at ?? raw.updatedAt ?? ""),
  };
}

export async function listDocuments(token: string): Promise<Document[]> {
  const response = await fetch(BASE, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(typeof data?.detail === "string" ? data.detail : "Failed to load documents");
  }
  const items = assertNotStub<unknown[]>(data);
  return items.map((item) => toDocument(item as Record<string, unknown>));
}

export async function uploadDocument(token: string, file: File): Promise<Document> {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch(`${BASE}/`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  const data = await response.json();
  if (!response.ok) {
    const message =
      typeof data?.detail === "object" && data.detail?.message
        ? String(data.detail.message)
        : typeof data?.detail === "string"
          ? data.detail
          : "Upload failed";
    throw new Error(message);
  }
  return toDocument(assertNotStub<Record<string, unknown>>(data));
}

export async function deleteDocument(token: string, id: string): Promise<void> {
  const response = await fetch(`${BASE}/${id}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (response.status === 204) return;
  const data = await response.json().catch(() => null);
  if (data && typeof data === "object" && "message" in data) {
    assertNotStub(data);
  }
  if (!response.ok) {
    throw new Error("Failed to delete document");
  }
}
