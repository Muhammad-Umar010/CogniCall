"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuthStore } from "@/store/auth-store";
import { BackendNotImplementedError, ApiError } from "@/lib/api/errors";

interface UseAsyncState<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
  backendPending: boolean;
  refresh: () => Promise<T | null>;
}

export function useAsyncQuery<T>(fetcher: (token: string) => Promise<T>): UseAsyncState<T> {
  const accessToken = useAuthStore((s) => s.accessToken);
  const restoreAttempted = useAuthStore((s) =>
    typeof (s as { restoreAttempted?: boolean }).restoreAttempted === "boolean"
      ? Boolean((s as { restoreAttempted?: boolean }).restoreAttempted)
      : true
  );
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [backendPending, setBackendPending] = useState(false);

  const refresh = useCallback(async () => {
    if (!accessToken) {
      if (!restoreAttempted) {
        setLoading(true);
        return null;
      }
      setLoading(false);
      setError("You must be signed in to load this data.");
      return null;
    }
    setLoading(true);
    setError(null);
    setBackendPending(false);
    try {
      const result = await fetcher(accessToken);
      setData(result);
      return result;
    } catch (err) {
      if (err instanceof BackendNotImplementedError) {
        setBackendPending(true);
        setData(null);
        setError(err.message);
      } else if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Unable to load data. Please try again.");
      }
      return null;
    } finally {
      setLoading(false);
    }
  }, [accessToken, fetcher, restoreAttempted]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { data, loading, error, backendPending, refresh };
}
