"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  Pause,
  Play,
  RotateCcw,
  Square,
  Zap,
} from "lucide-react";
import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { toast } from "sonner";
import { ErrorPanel, PageHeader } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Label, SelectField, Textarea } from "@/components/ui/input";
import { Panel, PanelHeader, ProgressBar } from "@/components/ui/primitives";
import { useAuth } from "@/features/auth/auth-context";
import { formatMinutesCompact } from "@/lib/natural-date";
import { cn, formatDateTime } from "@/lib/utils";
import { focusApi, projectsApi, tasksApi } from "@/services/productivity-api";
import type { FocusMode } from "@/types/productivity";

const MODES: { key: FocusMode; label: string; mins: number }[] = [
  { key: "pomodoro", label: "Pomodoro", mins: 25 },
  { key: "short_break", label: "Short break", mins: 5 },
  { key: "long_break", label: "Long break", mins: 15 },
  { key: "custom", label: "Custom", mins: 45 },
];

function formatClock(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

export default function FocusPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [mode, setMode] = useState<FocusMode>("pomodoro");
  const [customMins, setCustomMins] = useState("45");
  const [label, setLabel] = useState("");
  const [taskId, setTaskId] = useState("");
  const [projectId, setProjectId] = useState("");
  const [notes, setNotes] = useState("");
  const [nowMs, setNowMs] = useState(() => Date.now());

  const { data: active, refetch: refetchActive, error } = useQuery({
    queryKey: ["focus-active"],
    queryFn: focusApi.active,
    refetchOnWindowFocus: true,
  });

  const { data: history = [] } = useQuery({
    queryKey: ["focus-history"],
    queryFn: () => focusApi.history(25),
  });

  const { data: analytics } = useQuery({
    queryKey: ["focus-analytics"],
    queryFn: () => focusApi.analytics(30),
  });

  const { data: tasksData } = useQuery({
    queryKey: ["tasks", "focus-pick"],
    queryFn: () => tasksApi.list({ view: "active", page_size: 100 }),
  });

  const { data: projects = [] } = useQuery({
    queryKey: ["projects"],
    queryFn: () => projectsApi.list(false),
  });

  useEffect(() => {
    if (!active || active.status !== "running") return;
    const id = setInterval(() => setNowMs(Date.now()), 1000);
    return () => clearInterval(id);
  }, [active]);

  const invalidate = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["focus-active"] }),
      queryClient.invalidateQueries({ queryKey: ["focus-history"] }),
      queryClient.invalidateQueries({ queryKey: ["focus-analytics"] }),
      queryClient.invalidateQueries({ queryKey: ["my-day"] }),
      queryClient.invalidateQueries({ queryKey: ["tasks"] }),
      queryClient.invalidateQueries({ queryKey: ["projects"] }),
      queryClient.invalidateQueries({ queryKey: ["notifications"] }),
    ]);

  // Compute remaining purely from server timestamps so page reloads never drift or reset!
  const plannedSeconds = active
    ? active.planned_seconds
    : (mode === "custom" ? Math.max(1, Number(customMins) || 45) : MODES.find((m) => m.key === mode)!.mins) * 60;

  let elapsedSeconds = 0;
  if (active) {
    if (active.status === "running" && active.last_resumed_at) {
      const sinceResume = Math.max(0, Math.floor((nowMs - new Date(active.last_resumed_at).getTime()) / 1000));
      elapsedSeconds = active.elapsed_seconds + sinceResume;
    } else {
      elapsedSeconds = active.elapsed_seconds;
    }
  }
  const remainingSeconds = active ? Math.max(0, plannedSeconds - elapsedSeconds) : plannedSeconds;
  const pct = plannedSeconds > 0 ? Math.min(100, (elapsedSeconds / plannedSeconds) * 100) : 0;

  const startMut = useMutation({
    mutationFn: () =>
      focusApi.start({
        mode,
        planned_minutes: mode === "custom" ? Math.max(1, Number(customMins) || 45) : MODES.find((m) => m.key === mode)!.mins,
        label: label.trim() || undefined,
        task_id: taskId || null,
        project_id: projectId || null,
      }),
    onSuccess: () => {
      setNowMs(Date.now());
      void invalidate();
      toast.success("Focus session started.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not start session."),
  });

  const pauseMut = useMutation({
    mutationFn: (id: string) => focusApi.pause(id),
    onSuccess: () => void invalidate(),
  });

  const resumeMut = useMutation({
    mutationFn: (id: string) => focusApi.resume(id),
    onSuccess: () => {
      setNowMs(Date.now());
      void invalidate();
    },
  });

  const interruptMut = useMutation({
    mutationFn: (id: string) => focusApi.interrupt(id),
    onSuccess: () => {
      void invalidate();
      toast.info("Interruption recorded.");
    },
  });

  const completeMut = useMutation({
    mutationFn: (id: string) => focusApi.complete(id, { notes, sync_task_duration: true }),
    onSuccess: () => {
      setNotes("");
      void invalidate();
      toast.success("Focus session completed and logged!");
    },
  });

  const stopMut = useMutation({
    mutationFn: (id: string) => focusApi.stop(id, { notes, sync_task_duration: true }),
    onSuccess: () => {
      setNotes("");
      void invalidate();
      toast.info("Focus session stopped and saved.");
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Focus Timer"
        description="Server-timestamp backed Pomodoro and deep-work sessions that survive page refreshes."
      />

      {error ? (
        <ErrorPanel message={error instanceof Error ? error.message : "Could not load focus timer."} onRetry={() => refetchActive()} />
      ) : null}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Timer Card */}
        <Panel className="lg:col-span-6 p-6 flex flex-col items-center space-y-5">
          <div className="inline-flex flex-wrap justify-center rounded-md border border-[var(--border)] bg-[var(--surface-subtle)]/60 p-0.5">
            {MODES.map((m) => (
              <button
                key={m.key}
                type="button"
                disabled={Boolean(active)}
                onClick={() => setMode(m.key)}
                className={cn(
                  "rounded px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer disabled:opacity-50",
                  (active?.mode || mode) === m.key
                    ? "bg-[var(--surface)] text-[var(--text)] shadow-sm"
                    : "text-[var(--text-muted)] hover:text-[var(--text)]"
                )}
              >
                {m.label}
              </button>
            ))}
          </div>

          <div className="text-center space-y-2 w-full">
            <p className="font-mono text-6xl sm:text-7xl font-semibold tracking-tight tabular-nums text-[var(--text)]">
              {formatClock(remainingSeconds)}
            </p>
            {active ? (
              <div className="flex items-center justify-center gap-2 text-xs text-[var(--text-muted)]">
                <Badge variant={active.status === "running" ? "blue" : "amber"} className="capitalize">
                  {active.status}
                </Badge>
                <span>{active.label || active.task_title || "Deep work"}</span>
                <span className="font-mono">· {active.interruptions} interruptions</span>
              </div>
            ) : mode === "custom" ? (
              <div className="flex items-center justify-center gap-2 pt-1">
                <Label htmlFor="fc-mins">Minutes</Label>
                <Input
                  id="fc-mins"
                  type="number"
                  min={1}
                  max={240}
                  value={customMins}
                  onChange={(e) => setCustomMins(e.target.value)}
                  className="h-8 w-20 text-center font-mono text-xs"
                />
              </div>
            ) : null}
          </div>

          <ProgressBar value={pct} className="h-2 max-w-sm" />

          {!active ? (
            <div className="w-full max-w-sm space-y-2.5 pt-2">
              <Input
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                placeholder="Session focus label (optional)"
                className="h-8 text-xs"
              />
              <div className="grid grid-cols-2 gap-2">
                <SelectField aria-label="Link task" value={taskId} onChange={(e) => setTaskId(e.target.value)} className="h-8 text-xs">
                  <option value="">No task linked</option>
                  {(tasksData?.items || []).map((t) => (
                    <option key={t.id} value={t.id}>{t.title}</option>
                  ))}
                </SelectField>
                <SelectField aria-label="Link project" value={projectId} onChange={(e) => setProjectId(e.target.value)} className="h-8 text-xs">
                  <option value="">No project linked</option>
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </SelectField>
              </div>
              <Button className="w-full" onClick={() => startMut.mutate()} disabled={startMut.isPending}>
                <Play className="h-4 w-4" />
                <span>Start session</span>
              </Button>
            </div>
          ) : (
            <div className="w-full max-w-md space-y-3">
              <div className="flex flex-wrap justify-center gap-2">
                {active.status === "running" ? (
                  <Button variant="outline" size="sm" onClick={() => pauseMut.mutate(active.id)}>
                    <Pause className="h-3.5 w-3.5" /> Pause
                  </Button>
                ) : (
                  <Button size="sm" onClick={() => resumeMut.mutate(active.id)}>
                    <Play className="h-3.5 w-3.5" /> Resume
                  </Button>
                )}
                <Button variant="outline" size="sm" onClick={() => interruptMut.mutate(active.id)}>
                  <Zap className="h-3.5 w-3.5" /> Interruption
                </Button>
                <Button variant="secondary" size="sm" onClick={() => completeMut.mutate(active.id)}>
                  <CheckCircle2 className="h-3.5 w-3.5" /> Complete
                </Button>
                <Button variant="destructiveOutline" size="sm" onClick={() => stopMut.mutate(active.id)}>
                  <Square className="h-3.5 w-3.5" /> Stop
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => stopMut.mutate(active.id)}
                  title="Reset session"
                  aria-label="Reset session"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                </Button>
              </div>
              <Textarea
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Session notes (saved on complete or stop)..."
                className="min-h-[64px] text-xs"
              />
            </div>
          )}
        </Panel>

        {/* Focus Analytics */}
        <div className="lg:col-span-6 space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            <Panel className="p-3.5">
              <p className="text-[11px] text-[var(--text-muted)]">Today</p>
              <p className="mt-1 font-mono text-xl font-semibold tabular-nums">
                {formatMinutesCompact(analytics?.daily_minutes || 0)}
              </p>
            </Panel>
            <Panel className="p-3.5">
              <p className="text-[11px] text-[var(--text-muted)]">This week</p>
              <p className="mt-1 font-mono text-xl font-semibold tabular-nums">
                {formatMinutesCompact(analytics?.weekly_minutes || 0)}
              </p>
            </Panel>
            <Panel className="p-3.5 col-span-2 sm:col-span-1">
              <p className="text-[11px] text-[var(--text-muted)]">This month</p>
              <p className="mt-1 font-mono text-xl font-semibold tabular-nums">
                {formatMinutesCompact(analytics?.monthly_minutes || 0)}
              </p>
            </Panel>
          </div>

          <Panel>
            <PanelHeader>
              <h2 className="text-sm font-semibold">Daily focus minutes</h2>
              <span className="text-[11px] font-mono text-[var(--text-muted)] tabular-nums">
                Avg {analytics?.average_session_minutes || 0}m · {analytics?.total_sessions || 0}{" "}
                {(analytics?.total_sessions || 0) === 1 ? "session" : "sessions"}
              </span>
            </PanelHeader>
            <div className="h-[200px] p-3">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics?.daily_series || []} margin={{ top: 4, right: 6, left: -24, bottom: 0 }}>
                  <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={{ fontSize: 10, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} minTickGap={18} />
                  <YAxis tick={{ fontSize: 10, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)", borderRadius: "6px", fontSize: "12px" }} />
                  <Bar dataKey="minutes" name="Minutes" fill="#7c3aed" radius={[3, 3, 0, 0]} maxBarSize={22} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Panel>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Panel className="p-3.5 space-y-2">
              <p className="text-xs font-semibold">By project</p>
              {!analytics?.by_project.length ? (
                <p className="text-[11px] text-[var(--text-muted)]">No project sessions yet.</p>
              ) : (
                analytics.by_project.map((p) => (
                  <div key={p.name} className="flex justify-between text-xs font-mono tabular-nums">
                    <span className="truncate text-[var(--text-secondary)] font-sans">{p.name}</span>
                    <span>{formatMinutesCompact(p.minutes)}</span>
                  </div>
                ))
              )}
            </Panel>
            <Panel className="p-3.5 space-y-2">
              <p className="text-xs font-semibold">By task</p>
              {!analytics?.by_task.length ? (
                <p className="text-[11px] text-[var(--text-muted)]">Link a task when starting.</p>
              ) : (
                analytics.by_task.map((t) => (
                  <div key={t.name} className="flex justify-between text-xs font-mono tabular-nums">
                    <span className="truncate text-[var(--text-secondary)] font-sans">{t.name}</span>
                    <span>{formatMinutesCompact(t.minutes)}</span>
                  </div>
                ))
              )}
            </Panel>
          </div>
        </div>
      </div>

      {/* Session History */}
      <Panel>
        <PanelHeader>
          <h2 className="text-sm font-semibold">Session history</h2>
        </PanelHeader>
        <div className="divide-y divide-[var(--border)]">
          {history.length === 0 ? (
            <p className="p-8 text-center text-xs text-[var(--text-muted)]">No focus sessions logged yet.</p>
          ) : (
            history.map((s) => (
              <div key={s.id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 text-xs">
                <div className="space-y-0.5 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-[var(--text)]">{s.label || s.task_title || s.mode.replace("_", " ")}</span>
                    <Badge variant={s.status === "completed" ? "emerald" : s.status === "running" ? "blue" : "neutral"} className="capitalize">
                      {s.status}
                    </Badge>
                    {s.project_name ? <span className="text-[var(--text-muted)]">· {s.project_name}</span> : null}
                  </div>
                  {s.notes ? <p className="text-[11px] text-[var(--text-secondary)]">{s.notes}</p> : null}
                </div>
                <div className="font-mono text-[11px] text-[var(--text-muted)] tabular-nums">
                  {formatMinutesCompact(Math.round(s.actual_seconds / 60))} · {s.interruptions} int. · {formatDateTime(s.started_at, user?.profile.timezone)}
                </div>
              </div>
            ))
          )}
        </div>
      </Panel>
    </div>
  );
}
