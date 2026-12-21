"use client";

import { useQuery } from "@tanstack/react-query";
import { Flame, ListChecks, Target } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import React from "react";
import { Badge } from "@/components/ui/badge";
import { BrandMark, Panel, PanelHeader, ProgressBar, Skeleton } from "@/components/ui/primitives";

interface ShareSnapshot {
  label: string;
  owner_first_name: string;
  updated_at: string;
  goals?: { title: string; progress_pct: number; status: string }[];
  trackers?: { title: string; progress_pct: number; status: string }[];
  habits?: { name: string; current_streak: number; longest_streak: number; completion_30d_pct: number }[];
}

export default function PublicSharePage() {
  const params = useParams<{ token: string }>();
  const token = params?.token || "";

  const { data, isLoading, error } = useQuery({
    queryKey: ["public-share", token],
    queryFn: async () => {
      const res = await fetch(`/api/v1/public/share/${encodeURIComponent(token)}`);
      if (!res.ok) throw new Error("This progress link is invalid or has expired.");
      return (await res.json()) as ShareSnapshot;
    },
    enabled: Boolean(token),
  });

  if (isLoading) {
    return (
      <div className="mx-auto max-w-3xl px-6 py-12 space-y-4">
        <Skeleton className="h-8 w-52" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="mx-auto max-w-lg px-6 py-20 text-center space-y-3">
        <p className="text-sm font-semibold text-[var(--text)]">Link unavailable</p>
        <p className="text-xs text-[var(--text-muted)]">
          This read-only accountability link may have been revoked or expired.
        </p>
        <Link href="/login" className="text-xs font-medium text-[var(--accent)] hover:underline">
          Open Cadence
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-6 py-10 space-y-6">
      <div className="flex items-center justify-between border-b border-[var(--border)] pb-4">
        <div className="flex items-center gap-2.5">
          <BrandMark className="h-5 w-5" />
          <div>
            <h1 className="text-lg font-semibold text-[var(--text)]">{data.label}</h1>
            <p className="text-xs text-[var(--text-muted)]">
              Shared by {data.owner_first_name} · Read-only accountability snapshot
            </p>
          </div>
        </div>
        <Badge variant="emerald">Live</Badge>
      </div>

      {data.goals && data.goals.length > 0 ? (
        <Panel>
          <PanelHeader>
            <span className="flex items-center gap-2 text-sm font-semibold">
              <Target className="h-4 w-4 text-violet-600" /> Goals
            </span>
          </PanelHeader>
          <div className="p-4 space-y-3">
            {data.goals.map((g, i) => (
              <div key={i} className="space-y-1 text-xs">
                <div className="flex justify-between">
                  <span className="font-medium text-[var(--text)]">{g.title}</span>
                  <span className="font-mono text-[var(--text-muted)] tabular-nums">{g.progress_pct.toFixed(0)}%</span>
                </div>
                <ProgressBar value={g.progress_pct} className="h-1.5" />
              </div>
            ))}
          </div>
        </Panel>
      ) : null}

      {data.habits && data.habits.length > 0 ? (
        <Panel>
          <PanelHeader>
            <span className="flex items-center gap-2 text-sm font-semibold">
              <Flame className="h-4 w-4 text-amber-500" /> Habits &amp; Streaks
            </span>
          </PanelHeader>
          <div className="divide-y divide-[var(--border)]">
            {data.habits.map((h, i) => (
              <div key={i} className="flex items-center justify-between px-4 py-3 text-xs">
                <span className="font-medium text-[var(--text)]">{h.name}</span>
                <div className="flex items-center gap-3 font-mono text-[11px] text-[var(--text-muted)] tabular-nums">
                  <span>{h.current_streak}d streak</span>
                  <span>Best {h.longest_streak}d</span>
                  <span>{h.completion_30d_pct}% (30d)</span>
                </div>
              </div>
            ))}
          </div>
        </Panel>
      ) : null}

      {data.trackers && data.trackers.length > 0 ? (
        <Panel>
          <PanelHeader>
            <span className="flex items-center gap-2 text-sm font-semibold">
              <ListChecks className="h-4 w-4 text-[var(--accent)]" /> Trackers
            </span>
          </PanelHeader>
          <div className="p-4 space-y-3">
            {data.trackers.map((t, i) => (
              <div key={i} className="space-y-1 text-xs">
                <div className="flex justify-between">
                  <span className="font-medium text-[var(--text)]">{t.title}</span>
                  <span className="font-mono text-[var(--text-muted)] tabular-nums">{t.progress_pct.toFixed(0)}%</span>
                </div>
                <ProgressBar value={t.progress_pct} className="h-1.5" />
              </div>
            ))}
          </div>
        </Panel>
      ) : null}
    </div>
  );
}
