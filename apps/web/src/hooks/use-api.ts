"use client";

import { useState, useCallback } from "react";
import { useAuthStore } from "@/store/auth-store";
import { api } from "@/lib/api-client";

interface UseApiOptions {
  onSuccess?: (data: unknown) => void;
  onError?: (error: Error) => void;
}

export function useApi<T>(endpoint: string, options: UseApiOptions = {}) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const accessToken = useAuthStore((s) => s.accessToken);

  const fetch = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await api.get<T>(endpoint, { token: accessToken ?? undefined });
      setData(result);
      options.onSuccess?.(result);
      return result;
    } catch (err) {
      const apiError = err instanceof Error ? err : new Error("API request failed");
      setError(apiError);
      options.onError?.(apiError);
      throw apiError;
    } finally {
      setLoading(false);
    }
  }, [endpoint, accessToken, options]);

  return { data, loading, error, fetch };
}
