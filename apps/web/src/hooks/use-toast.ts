"use client";

import { useCallback, useEffect, useState } from "react";

export interface ToastMessage {
  id: string;
  title?: string;
  description?: string;
  variant?: "default" | "destructive";
}

let toastCounter = 0;
const listeners = new Set<(toasts: ToastMessage[]) => void>();
let memoryToasts: ToastMessage[] = [];

function emit() {
  listeners.forEach((listener) => listener([...memoryToasts]));
}

export function useToast() {
  const [toasts, setToasts] = useState<ToastMessage[]>(memoryToasts);

  useEffect(() => {
    listeners.add(setToasts);
    return () => {
      listeners.delete(setToasts);
    };
  }, []);

  const dismiss = useCallback((id: string) => {
    memoryToasts = memoryToasts.filter((t) => t.id !== id);
    emit();
  }, []);

  const toastFn = useCallback(
    (message: Omit<ToastMessage, "id">) => {
      const id = String(++toastCounter);
      memoryToasts = [...memoryToasts, { ...message, id }];
      emit();
      setTimeout(() => dismiss(id), 5000);
    },
    [dismiss]
  );

  return { toasts, toast: toastFn, dismiss };
}

export function toast(message: Omit<ToastMessage, "id">) {
  const id = String(++toastCounter);
  memoryToasts = [...memoryToasts, { ...message, id }];
  emit();
  setTimeout(() => {
    memoryToasts = memoryToasts.filter((t) => t.id !== id);
    emit();
  }, 5000);
}
