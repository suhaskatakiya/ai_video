"use client";

import { useEffect, useState } from "react";

import { fetchBackendHealth, type BackendHealthPayload } from "@/lib/api";
import { cn } from "@/lib/utils";

type ConnectionState = "checking" | "online" | "offline";

interface ApiStatusBadgeProps {
  className?: string;
  onStatusLoaded?: (payload: BackendHealthPayload | null) => void;
}

export function ApiStatusBadge({ className, onStatusLoaded }: ApiStatusBadgeProps) {
  const [state, setState] = useState<ConnectionState>("checking");

  useEffect(() => {
    const controller = new AbortController();
    fetchBackendHealth(controller.signal)
      .then((payload) => {
        setState("online");
        onStatusLoaded?.(payload);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setState("offline");
          onStatusLoaded?.(null);
        }
      });

    return () => controller.abort();
  }, [onStatusLoaded]);

  const label =
    state === "online"
      ? "API Connected"
      : state === "offline"
        ? "API Offline"
        : "Checking API";

  const dotClass =
    state === "online"
      ? "bg-emerald-500"
      : state === "offline"
        ? "bg-amber-500"
        : "bg-muted-foreground/60 animate-pulse-soft";

  return (
    <span
      className={cn(
        "inline-flex items-center gap-2 rounded-full border border-border bg-card px-3 py-1 font-mono text-[11px] font-medium text-muted-foreground",
        className
      )}
      title="Live status check against GET /api/v1/health"
    >
      <span className={cn("h-2 w-2 rounded-full", dotClass)} />
      {label}
    </span>
  );
}
