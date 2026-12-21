"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  Calendar,
  Check,
  Clock,
  Plus,
  Repeat,
  Save,
  Sparkles,
  Timer,
} from "lucide-react";
import Link from "next/link";
import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { ErrorPanel, PageHeader } from "@/components/shared/states";
import { Badge, PriorityBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Panel, PanelHeader, ProgressBar, Skeleton } from "@/components/ui/primitives";
import { QuickAddTaskDialog } from "@/features/tasks/quick-add-dialog";
import { cn, COLOR_DOT_CLASSES, formatShortDate } from "@/lib/utils";
import { habitsApi, myDayApi, tasksApi } from "@/services/productivity-api";
import type { DailyPriority } from "@/types/productivity";

export default function MyDayPage() {
  const queryClient = useQueryClient();
  const [quickOpen, setQuickOpen] = useState(false);
  const [priorities, setPriorities] = useState<DailyPriority[]>([
    { rank: 1, title: "", is_completed: false },
    { rank: 2, title: "", is_completed: false },
    { rank: 3, title: "", is_completed: false },
  ]);
  const [dailyGoals, setDailyGoals] = useState("");
  const [noteContent, setNoteContent] = useState("");
  const [slotInputs, setSlotInputs] = useState<Record<string, string>>({});

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["my-day"],
    queryFn: () => myDayApi.get(),
  });

  useEffect(() => {
    if (!data) return;
    setDailyGoals(data.daily_goals_text || "");
    setNoteContent(data.note_content || "");
    const next: DailyPriority[] = [1, 2, 3].map((rank) => {
      const found = data.priorities.find((p) => p.rank === rank);
      return found
        ? { rank, title: found.title, task_id: found.task_id, is_completed: found.is_completed }
        : { rank, title: "", is_completed: false };
    });
    setPriorities(next);
  }, [data]);

  const invalidate = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["my-day"] }),
      queryClient.invalidateQueries({ queryKey: ["tasks"] }),
      queryClient.invalidateQueries({ queryKey: ["habits"] }),
      queryClient.invalidateQueries({ queryKey: ["calendar"] }),
    ]);

  const savePlanMut = useMutation({
    mutationFn: (overridePriorities?: DailyPriority[]) => {
      const clean = (overridePriorities || priorities)
        .filter((p) => p.title.trim())
        .map((p) => ({ rank: p.rank, title: p.title.trim(), is_completed: p.is_completed }));
      return myDayApi.update({
        daily_goals_text: dailyGoals,
        note_content: noteContent,
        priorities: clean,
      });
    },
    onSuccess: () => {
      void invalidate();
      toast.success("Daily plan saved.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not save plan."),
  });

  const completeTaskMut = useMutation({
    mutationFn: ({ id, done }: { id: string; done: boolean }) =>
      tasksApi.update(id, { status: done ? "done" : "todo" }),
    onSuccess: () => {
      void invalidate();
      toast.success("Task updated.");
    },
  });

  const moveTaskToDateMut = useMutation({
    mutationFn: ({ id, dateStr }: { id: string; dateStr: string }) =>
      tasksApi.update(id, { due_at: `${dateStr}T17:00:00Z` }),
    onSuccess: () => {
      void invalidate();
      toast.success("Task rescheduled.");
    },
  });

  const scheduleSlotMut = useMutation({
    mutationFn: ({ id, hourStr }: { id: string; hourStr: string }) => {
      const [hh, mm] = hourStr.split(":").map(Number);
      const start = new Date();
      start.setHours(hh, mm || 0, 0, 0);
      const end = new Date(start.getTime() + 60 * 60 * 1000);
      return tasksApi.update(id, {
        scheduled_start: start.toISOString(),
        scheduled_end: end.toISOString(),
      });
    },
    onSuccess: () => {
      void invalidate();
      toast.success("Task scheduled into timeline.");
    },
  });

  const toggleHabitMut = useMutation({
    mutationFn: ({ id, target, done }: { id: string; target: number; done: boolean }) =>
      habitsApi.log(id, { value: done ? target : 0, completed: done }),
    onSuccess: () => void invalidate(),
  });

  if (isLoading || !data) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-56" />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <Skeleton className="h-64 lg:col-span-7" />
          <Skeleton className="h-64 lg:col-span-5" />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="My Day"
        description={`${formatShortDate(data.plan_date)} (${data.timezone}) · ${data.completion_pct.toFixed(0)}% complete`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="outline" size="sm" asChild>
              <Link href="/ai-planner">
                <Sparkles className="h-3.5 w-3.5" />
                <span>AI Plan</span>
              </Link>
            </Button>
            <Button variant="outline" size="sm" asChild>
              <Link href="/focus">
                <Timer className="h-3.5 w-3.5" />
                <span>{data.focus_minutes_today}m / {data.focus_target_minutes}m focus</span>
              </Link>
            </Button>
            <Button size="sm" onClick={() => setQuickOpen(true)}>
              <Plus className="h-3.5 w-3.5" />
              <span>Add task</span>
            </Button>
          </div>
        }
      />

      {error ? (
        <ErrorPanel message={error instanceof Error ? error.message : "Could not load My Day."} onRetry={() => refetch()} />
      ) : null}

      <Panel className="p-4 space-y-2">
        <div className="flex items-center justify-between text-xs">
          <span className="font-medium text-[var(--text)]">Daily completion progress</span>
          <span className="font-mono tabular-nums text-[var(--accent)] font-semibold">
            {data.completion_pct.toFixed(0)}%
          </span>
        </div>
        <ProgressBar value={data.completion_pct} className="h-2" />
      </Panel>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left main planner column */}
        <div className="lg:col-span-7 space-y-5">
          {/* Top 3 priorities */}
          <Panel>
            <PanelHeader>
              <h2 className="text-sm font-semibold text-[var(--text)]">Top 3 priorities</h2>
              <Button variant="outline" size="sm" className="h-7 text-xs" onClick={() => savePlanMut.mutate(undefined)}>
                <Save className="h-3 w-3" />
                <span>Save plan</span>
              </Button>
            </PanelHeader>
            <div className="p-4 space-y-2.5">
              {priorities.map((p, idx) => (
                <div key={p.rank} className="flex items-center gap-2.5">
                  <button
                    type="button"
                    aria-label={`Toggle priority ${p.rank}`}
                    onClick={() => {
                      const next = priorities.map((item, i) =>
                        i === idx ? { ...item, is_completed: !item.is_completed } : item
                      );
                      setPriorities(next);
                      if (p.title.trim()) savePlanMut.mutate(next);
                    }}
                    className={cn(
                      "flex h-5 w-5 shrink-0 items-center justify-center rounded border cursor-pointer",
                      p.is_completed
                        ? "border-[var(--success)] bg-[var(--success)] text-white"
                        : "border-[var(--border-strong)]"
                    )}
                  >
                    {p.is_completed ? <Check className="h-3 w-3" /> : null}
                  </button>
                  <span className="font-mono text-xs text-[var(--text-muted)] w-4">{p.rank}.</span>
                  <Input
                    value={p.title}
                    onChange={(e) =>
                      setPriorities((prev) =>
                        prev.map((item, i) => (i === idx ? { ...item, title: e.target.value } : item))
                      )
                    }
                    placeholder={`Priority #${p.rank}`}
                    className={cn("h-8 text-xs", p.is_completed ? "line-through text-[var(--text-muted)]" : "")}
                  />
                </div>
              ))}
            </div>
          </Panel>

          {/* Daily timeline */}
          <Panel>
            <PanelHeader>
              <h2 className="text-sm font-semibold text-[var(--text)]">Today&apos;s timeline</h2>
              <Link href="/calendar" className="text-xs font-medium text-[var(--accent)] hover:underline">
                Open Calendar
              </Link>
            </PanelHeader>
            <div className="divide-y divide-[var(--border)]">
              {data.scheduled_tasks.length === 0 && data.upcoming_events.length === 0 ? (
                <p className="px-5 py-6 text-center text-xs text-[var(--text-muted)]">
                  No time-blocked tasks or events today. Assign a time slot below or open Calendar.
                </p>
              ) : (
                <>
                  {data.upcoming_events.map((ev) => (
                    <div key={ev.uid} className="flex items-center justify-between px-5 py-2.5 text-xs">
                      <span className="flex items-center gap-2 min-w-0">
                        <Calendar className="h-3.5 w-3.5 text-[var(--accent)] shrink-0" />
                        <span className="font-medium truncate">{ev.title}</span>
                      </span>
                      <span className="font-mono text-[11px] text-[var(--text-muted)] shrink-0 tabular-nums">
                        {ev.all_day
                          ? "All day"
                          : new Date(ev.start_at).toLocaleTimeString([], {
                              hour: "2-digit",
                              minute: "2-digit",
                              timeZone: data.timezone || "UTC",
                            })}
                      </span>
                    </div>
                  ))}
                  {data.scheduled_tasks.map((t) => (
                    <div key={t.id} className="flex items-center justify-between gap-3 px-5 py-2.5 text-xs">
                      <div className="flex items-center gap-2.5 min-w-0">
                        <button
                          type="button"
                          onClick={() => completeTaskMut.mutate({ id: t.id, done: t.status !== "done" })}
                          className={cn(
                            "flex h-4 w-4 shrink-0 items-center justify-center rounded border cursor-pointer",
                            t.status === "done" ? "border-[var(--success)] bg-[var(--success)] text-white" : "border-[var(--border-strong)]"
                          )}
                        >
                          {t.status === "done" ? <Check className="h-3 w-3" /> : null}
                        </button>
                        <span className={cn("truncate font-medium", t.status === "done" ? "line-through text-[var(--text-muted)]" : "")}>
                          {t.title}
                        </span>
                      </div>
                      <span className="inline-flex items-center gap-1 font-mono text-[11px] text-[var(--text-muted)] shrink-0 tabular-nums">
                        <Clock className="h-3 w-3" />
                        {t.scheduled_start
                          ? new Date(t.scheduled_start).toLocaleTimeString([], {
                              hour: "2-digit",
                              minute: "2-digit",
                              timeZone: data.timezone || "UTC",
                            })
                          : ""}
                      </span>
                    </div>
                  ))}
                </>
              )}
            </div>
          </Panel>

          {/* Tasks due today (with manual slot scheduling) */}
          <Panel>
            <PanelHeader>
              <h2 className="text-sm font-semibold text-[var(--text)]">Due today ({data.due_today_tasks.length})</h2>
              <Link href="/tasks" className="text-xs text-[var(--accent)] hover:underline">All tasks</Link>
            </PanelHeader>
            <div className="divide-y divide-[var(--border)]">
              {data.due_today_tasks.length === 0 ? (
                <p className="px-5 py-5 text-center text-xs text-[var(--text-muted)]">No unscheduled tasks due today.</p>
              ) : (
                data.due_today_tasks.map((t) => (
                  <div key={t.id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-2.5 text-xs">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <button
                        type="button"
                        onClick={() => completeTaskMut.mutate({ id: t.id, done: true })}
                        className="h-4 w-4 rounded border border-[var(--border-strong)] cursor-pointer hover:border-[var(--accent)]"
                        aria-label={`Complete ${t.title}`}
                      />
                      <span className="font-medium truncate">{t.title}</span>
                      <PriorityBadge priority={t.priority} />
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Input
                        type="time"
                        className="h-7 w-24 text-[11px]"
                        value={slotInputs[t.id] || "10:00"}
                        onChange={(e) => setSlotInputs((p) => ({ ...p, [t.id]: e.target.value }))}
                      />
                      <Button
                        variant="outline"
                        size="sm"
                        className="h-7 text-[11px]"
                        onClick={() => scheduleSlotMut.mutate({ id: t.id, hourStr: slotInputs[t.id] || "10:00" })}
                      >
                        Block
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </Panel>

          {/* Overdue (never auto-moved — explicit user confirmation action) */}
          {data.overdue_tasks.length > 0 ? (
            <Panel className="border-rose-200 dark:border-rose-900/60">
              <PanelHeader>
                <span className="flex items-center gap-2 text-sm font-semibold text-[var(--destructive)]">
                  <AlertTriangle className="h-4 w-4" />
                  Overdue ({data.overdue_tasks.length})
                </span>
                <span className="text-[11px] text-[var(--text-muted)]">Not auto-moved — reschedule manually</span>
              </PanelHeader>
              <div className="divide-y divide-[var(--border)]">
                {data.overdue_tasks.map((t) => (
                  <div key={t.id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-2.5 text-xs">
                    <div className="min-w-0">
                      <p className="font-medium truncate">{t.title}</p>
                      <p className="text-[11px] text-[var(--destructive)] font-mono">
                        Due {formatShortDate(t.due_at)}
                      </p>
                    </div>
                    <Button
                      variant="outline"
                      size="sm"
                      className="h-7 text-[11px]"
                      onClick={() => moveTaskToDateMut.mutate({ id: t.id, dateStr: data.plan_date })}
                    >
                      Move to today
                      <ArrowRight className="h-3 w-3" />
                    </Button>
                  </div>
                ))}
              </div>
            </Panel>
          ) : null}

          {data.completed_today_tasks.length > 0 ? (
            <Panel>
              <PanelHeader>
                <h2 className="text-sm font-semibold text-[var(--text)]">
                  Completed today ({data.completed_today_tasks.length})
                </h2>
              </PanelHeader>
              <div className="divide-y divide-[var(--border)] px-5 py-1">
                {data.completed_today_tasks.map((t) => (
                  <div key={t.id} className="flex items-center gap-2 py-2 text-xs text-[var(--text-muted)] line-through">
                    <Check className="h-3.5 w-3.5 text-[var(--success)]" />
                    {t.title}
                  </div>
                ))}
              </div>
            </Panel>
          ) : null}
        </div>

        {/* Right column: Habits, Goals, Daily notes */}
        <div className="lg:col-span-5 space-y-5">
          <Panel>
            <PanelHeader>
              <span className="flex items-center gap-2 text-sm font-semibold text-[var(--text)]">
                <Repeat className="h-4 w-4 text-[var(--text-muted)]" />
                Habit checklist
              </span>
              <Link href="/habits" className="text-xs text-[var(--accent)] hover:underline">Manage</Link>
            </PanelHeader>
            <div className="divide-y divide-[var(--border)]">
              {data.habits_today.length === 0 ? (
                <p className="px-5 py-5 text-center text-xs text-[var(--text-muted)]">No habits scheduled yet.</p>
              ) : (
                data.habits_today.map((h) => (
                  <div key={h.id} className="flex items-center justify-between px-5 py-2.5 text-xs">
                    <button
                      type="button"
                      onClick={() => toggleHabitMut.mutate({ id: h.id, target: h.target_value, done: !h.completed_today })}
                      className="flex items-center gap-2.5 text-left cursor-pointer min-w-0"
                    >
                      <span
                        className={cn(
                          "flex h-4 w-4 shrink-0 items-center justify-center rounded border",
                          h.completed_today ? "border-emerald-600 bg-emerald-600 text-white" : "border-[var(--border-strong)]"
                        )}
                      >
                        {h.completed_today ? <Check className="h-3 w-3" /> : null}
                      </span>
                      <span className={cn("font-medium truncate", h.completed_today ? "line-through text-[var(--text-muted)]" : "")}>
                        {h.name}
                      </span>
                    </button>
                    <Badge variant="neutral" className="font-mono text-[10px]">
                      {h.current_streak}d
                    </Badge>
                  </div>
                ))
              )}
            </div>
          </Panel>

          <Panel>
            <PanelHeader>
              <h2 className="text-sm font-semibold text-[var(--text)]">Active goals</h2>
              <Link href="/goals" className="text-xs text-[var(--accent)] hover:underline">All goals</Link>
            </PanelHeader>
            <div className="divide-y divide-[var(--border)] px-5 py-1">
              {data.active_goals.length === 0 ? (
                <p className="py-5 text-center text-xs text-[var(--text-muted)]">No active goals yet.</p>
              ) : (
                data.active_goals.map((g) => (
                  <div key={g.id} className="py-2.5 space-y-1.5 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="flex items-center gap-2 font-medium truncate">
                        <span className={cn("h-2 w-2 rounded-full", COLOR_DOT_CLASSES[g.category_color || "blue"])} />
                        {g.title}
                      </span>
                      <span className="font-mono tabular-nums text-[var(--text-muted)]">
                        {Math.round(g.progress_pct)}%
                      </span>
                    </div>
                    <ProgressBar value={g.progress_pct} />
                  </div>
                ))
              )}
            </div>
          </Panel>

          <Panel>
            <PanelHeader>
              <h2 className="text-sm font-semibold text-[var(--text)]">Daily goals & notes</h2>
              <Button variant="outline" size="sm" className="h-7 text-xs" onClick={() => savePlanMut.mutate(undefined)}>
                Save
              </Button>
            </PanelHeader>
            <div className="p-4 space-y-3">
              <Textarea
                value={dailyGoals}
                onChange={(e) => setDailyGoals(e.target.value)}
                placeholder="What makes today a win?"
                className="min-h-[68px] text-xs"
              />
              <Textarea
                value={noteContent}
                onChange={(e) => setNoteContent(e.target.value)}
                placeholder="Daily scratchpad, reflections, meeting notes..."
                className="min-h-[120px] text-xs"
              />
            </div>
          </Panel>
        </div>
      </div>

      <QuickAddTaskDialog open={quickOpen} onOpenChange={setQuickOpen} defaultStatus="todo" />
    </div>
  );
}
