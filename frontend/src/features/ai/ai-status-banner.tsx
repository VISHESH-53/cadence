"use client";

import { AlertCircle, CheckCircle2 } from "lucide-react";
import React from "react";
import type { AIStatus } from "@/types/ai-lifeos";

export function AIStatusBanner({ status }: { status?: AIStatus | null }) {
  if (!status) return null;
  if (!status.ai_enabled) {
    return (
      <div className="flex items-center gap-2 rounded-md border border-amber-200 dark:border-amber-900/60 bg-[var(--warning-soft)] px-3 py-2 text-xs text-[var(--text)]">
        <AlertCircle className="h-3.5 w-3.5 shrink-0 text-[var(--warning)]" />
        <span>AI features are disabled in your privacy settings under My AI Profile.</span>
      </div>
    );
  }
  if (status.ai_configured) {
    return (
      <div className="flex flex-wrap items-center gap-2 rounded-md border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-[11px] text-[var(--text-muted)]">
        <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[var(--success)]" />
        <span>
          Hybrid AI active: <strong className="text-[var(--text)]">{status.provider}</strong> ({status.model})
          {status.routing_configured ? " · Live Google Maps routing enabled" : " · Live routing unconfigured (manual travel durations)"}
        </span>
      </div>
    );
  }
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] px-3 py-2 text-xs text-[var(--text-secondary)]">
      <div className="flex items-center gap-2">
        <AlertCircle className="h-3.5 w-3.5 shrink-0 text-[var(--accent)]" />
        <span>
          <strong>Deterministic Engine Mode:</strong> Plans, conflicts, memories, travel checks, and reviews run live on your real database. Set <code className="font-mono text-[11px]">AI_PROVIDER</code> + <code className="font-mono text-[11px]">AI_API_KEY</code> for LLM reasoning and <code className="font-mono text-[11px]">GOOGLE_MAPS_API_KEY</code> for live route durations.
        </span>
      </div>
    </div>
  );
}
