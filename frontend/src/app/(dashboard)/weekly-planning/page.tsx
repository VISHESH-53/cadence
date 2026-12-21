"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarRange, CheckCircle2, Mail, Sparkles } from "lucide-react";
import React from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelHeader, ProgressBar } from "@/components/ui/primitives";
import { AIStatusBanner } from "@/features/ai/ai-status-banner";
import { aiApi } from "@/services/ai-api";

export default function WeeklyPlanningPage() {
  const queryClient = useQueryClient();
  const { data: status } = useQuery({ queryKey: ["ai-status"], queryFn: () => aiApi.status() });
  const { data: history = [] } = useQuery({
    queryKey: ["ai-reviews"],
    queryFn: () => aiApi.listReviews(),
  });

  const weeklyMut = useMutation({
    mutationFn: (mode: "plan" | "review") => aiApi.createWeeklyReview({ mode }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["ai-reviews"] });
      toast.success(res.review_type === "weekly_plan" ? "Weekly plan generated." : "Weekly review generated.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not generate weekly report."),
  });

  const emailMut = useMutation({
    mutationFn: () => aiApi.sendWeeklyDigestEmail(),
    onSuccess: (res) => toast.success(res.message),
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not send digest email."),
  });

  const latest = history.find((r) => r.review_type === "weekly_plan" || r.review_type === "weekly_review");
  const payload = (latest?.payload_json || {}) as {
    weekly_priorities?: { id: string; title: string; priority: string; due_at: string | null }[];
    habit_done?: number;
    habit_target?: number;
    focus_minutes?: number;
    focus_target_minutes?: number;
    completed_count?: number;
    due_count?: number;
    events_count?: number;
    travels?: { id: string; destination: string; departure_time: string }[];
    goals?: { id: string; title: string; progress_pct: number }[];
    recommendations?: string[];
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Weekly Planning"
        description="Analyze weekly priorities, goal targets, habits, calendar events, and upcoming travel."
        actions={
          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={() => weeklyMut.mutate("plan")} disabled={weeklyMut.isPending}>
              <Sparkles className="h-3.5 w-3.5" /> Generate weekly plan
            </Button>
            <Button variant="outline" size="sm" onClick={() => weeklyMut.mutate("review")} disabled={weeklyMut.isPending}>
              <CheckCircle2 className="h-3.5 w-3.5" /> Run weekly review
            </Button>
            <Button variant="outline" size="sm" onClick={() => emailMut.mutate()} disabled={emailMut.isPending}>
              <Mail className="h-3.5 w-3.5" /> Email digest
            </Button>
          </div>
        }
      />

      <AIStatusBanner status={status} />

      {latest ? (
        <div className="space-y-5">
          <Panel className="p-4 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <CalendarRange className="h-4 w-4 text-[var(--accent)]" />
                <Badge variant="blue">{latest.review_type.replace("_", " ")}</Badge>
                <span className="font-mono text-xs text-[var(--text-muted)]">
                  {latest.period_start} → {latest.period_end}
                </span>
              </div>
              <Badge>{latest.ai_mode}</Badge>
            </div>
            <p className="text-xs leading-relaxed text-[var(--text)]">{latest.summary_text}</p>
          </Panel>

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <Panel className="p-3.5">
              <p className="text-[11px] text-[var(--text-muted)]">Completed / Due</p>
              <p className="mt-1 font-mono text-xl font-semibold tabular-nums">
                {payload.completed_count ?? 0} / {payload.due_count ?? 0}
              </p>
            </Panel>
            <Panel className="p-3.5">
              <p className="text-[11px] text-[var(--text-muted)]">Habit Target</p>
              <p className="mt-1 font-mono text-xl font-semibold tabular-nums">
                {payload.habit_done ?? 0} / {payload.habit_target ?? 0}
              </p>
            </Panel>
            <Panel className="p-3.5">
              <p className="text-[11px] text-[var(--text-muted)]">Focus Minutes</p>
              <p className="mt-1 font-mono text-xl font-semibold tabular-nums">
                {payload.focus_minutes ?? 0}m
              </p>
            </Panel>
            <Panel className="p-3.5">
              <p className="text-[11px] text-[var(--text-muted)]">Events / Trips</p>
              <p className="mt-1 font-mono text-xl font-semibold tabular-nums">
                {payload.events_count ?? 0} / {payload.travels?.length ?? 0}
              </p>
            </Panel>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <Panel className="lg:col-span-6">
              <PanelHeader>
                <h2 className="text-sm font-semibold">Weekly Priorities &amp; Recommendations</h2>
              </PanelHeader>
              <div className="p-4 space-y-3 text-xs">
                {(payload.weekly_priorities || []).length === 0 ? (
                  <p className="text-[var(--text-muted)]">No tasks due this week.</p>
                ) : (
                  <div className="space-y-1.5">
                    {payload.weekly_priorities!.map((t) => (
                      <div key={t.id} className="flex items-center justify-between border-b border-[var(--border)] pb-1.5">
                        <span className="font-medium text-[var(--text)]">{t.title}</span>
                        <Badge>{t.priority}</Badge>
                      </div>
                    ))}
                  </div>
                )}
                {(payload.recommendations || []).length > 0 ? (
                  <div className="rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] p-3 space-y-1">
                    <p className="font-semibold text-[var(--text)]">AI Observations</p>
                    {payload.recommendations!.map((r, i) => (
                      <p key={i} className="text-[var(--text-secondary)]">• {r}</p>
                    ))}
                  </div>
                ) : null}
              </div>
            </Panel>

            <Panel className="lg:col-span-6">
              <PanelHeader>
                <h2 className="text-sm font-semibold">Goal Progress</h2>
              </PanelHeader>
              <div className="p-4 space-y-3 text-xs">
                {(payload.goals || []).length === 0 ? (
                  <p className="text-[var(--text-muted)]">No active goals tracked.</p>
                ) : (
                  payload.goals!.map((g) => (
                    <div key={g.id} className="space-y-1">
                      <div className="flex justify-between">
                        <span className="font-medium text-[var(--text)]">{g.title}</span>
                        <span className="font-mono text-[var(--text-muted)] tabular-nums">{g.progress_pct}%</span>
                      </div>
                      <ProgressBar value={g.progress_pct} className="h-1.5" />
                    </div>
                  ))
                )}
              </div>
            </Panel>
          </div>
        </div>
      ) : (
        <Panel className="p-8 text-center text-xs text-[var(--text-muted)] space-y-3">
          <p>Generate your first weekly plan or review to inspect live tasks, habits, goals, and travel impacts.</p>
          <Button size="sm" onClick={() => weeklyMut.mutate("plan")} disabled={weeklyMut.isPending}>
            <Sparkles className="h-3.5 w-3.5" /> Generate weekly plan
          </Button>
        </Panel>
      )}

      {/* History */}
      <Panel>
        <PanelHeader>
          <h2 className="text-sm font-semibold">Briefings &amp; Review History ({history.length})</h2>
        </PanelHeader>
        <div className="divide-y divide-[var(--border)]">
          {history.length === 0 ? (
            <p className="px-5 py-6 text-center text-xs text-[var(--text-muted)]">No reviews recorded yet.</p>
          ) : (
            history.map((r) => (
              <div key={r.id} className="px-5 py-3 text-xs space-y-1">
                <div className="flex items-center gap-2">
                  <Badge>{r.review_type.replace("_", " ")}</Badge>
                  <span className="font-mono text-[11px] text-[var(--text-muted)]">
                    {r.period_start}{r.period_end !== r.period_start ? ` → ${r.period_end}` : ""}
                  </span>
                </div>
                <p className="text-[var(--text-secondary)]">{r.summary_text}</p>
              </div>
            ))
          )}
        </div>
      </Panel>
    </div>
  );
}
