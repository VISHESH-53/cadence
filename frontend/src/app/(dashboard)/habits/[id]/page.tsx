"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Flame, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import React, { useState } from "react";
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
import { ErrorPanel } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, SelectField } from "@/components/ui/input";
import { Panel, PanelHeader, Skeleton } from "@/components/ui/primitives";
import { cn, COLOR_DOT_CLASSES } from "@/lib/utils";
import { habitsApi } from "@/services/productivity-api";
import type { HabitFrequency } from "@/types/productivity";

export default function HabitDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [days, setDays] = useState(90);
  const [logVal, setLogVal] = useState("");
  const [logNote, setLogNote] = useState("");

  const { data: habit, isLoading, error, refetch } = useQuery({
    queryKey: ["habit-detail", id, days],
    queryFn: () => habitsApi.detail(id, days),
    enabled: Boolean(id),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["habit-detail", id] });
    queryClient.invalidateQueries({ queryKey: ["habits"] });
  };

  const logTodayMut = useMutation({
    mutationFn: () =>
      habitsApi.log(id, {
        value: Number(logVal || habit?.target_value || 1),
        note: logNote || undefined,
      }),
    onSuccess: () => {
      setLogVal("");
      setLogNote("");
      invalidate();
      toast.success("Habit check-in saved.");
    },
  });

  const schedMut = useMutation({
    mutationFn: (frequency_type: HabitFrequency) => habitsApi.update(id, { frequency_type }),
    onSuccess: () => {
      invalidate();
      toast.success("Schedule updated. Historical records preserved.");
    },
  });

  const deleteMut = useMutation({
    mutationFn: () => habitsApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["habits"] });
      router.replace("/habits");
      toast.success("Habit deleted.");
    },
  });

  if (isLoading) return <Skeleton className="h-96 w-full" />;
  if (error || !habit) {
    return (
      <div className="space-y-4">
        <Link href="/habits" className="inline-flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to habits
        </Link>
        <ErrorPanel message={error instanceof Error ? error.message : "Habit not found."} onRetry={() => refetch()} />
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
        <div className="space-y-1.5">
          <Link href="/habits" className="inline-flex items-center gap-1.5 text-xs text-[var(--text-muted)] hover:text-[var(--text)]">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to habits
          </Link>
          <div className="flex items-center gap-2.5">
            <span className={cn("h-3 w-3 rounded-full", COLOR_DOT_CLASSES[habit.color])} />
            <h1 className="text-xl font-semibold tracking-tight">{habit.name}</h1>
            {habit.is_paused ? <Badge variant="amber">Paused</Badge> : null}
          </div>
          {habit.description ? <p className="text-sm text-[var(--text-muted)]">{habit.description}</p> : null}
        </div>
        <div className="flex items-center gap-2">
          <SelectField value={String(days)} onChange={(e) => setDays(Number(e.target.value))} className="h-8 w-28 text-xs">
            <option value="30">30 days</option>
            <option value="90">90 days</option>
            <option value="180">180 days</option>
          </SelectField>
          <SelectField
            aria-label="Habit frequency"
            value={habit.frequency_type}
            onChange={(e) => schedMut.mutate(e.target.value as HabitFrequency)}
            className="h-8 w-36 text-xs"
          >
            <option value="daily">Daily</option>
            <option value="weekdays">Weekdays</option>
            <option value="custom_interval">Custom interval</option>
          </SelectField>
          <Button variant="destructiveOutline" size="iconSm" aria-label="Delete habit" onClick={() => deleteMut.mutate()}>
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3.5">
        <Panel className="p-4">
          <p className="text-xs text-[var(--text-muted)]">Current streak</p>
          <p className="mt-1 flex items-center gap-1.5 font-mono text-2xl font-semibold tabular-nums">
            <Flame className="h-5 w-5 text-amber-500" /> {habit.current_streak}d
          </p>
        </Panel>
        <Panel className="p-4">
          <p className="text-xs text-[var(--text-muted)]">Longest streak</p>
          <p className="mt-1 font-mono text-2xl font-semibold tabular-nums">{habit.longest_streak}d</p>
        </Panel>
        <Panel className="p-4">
          <p className="text-xs text-[var(--text-muted)]">30d consistency</p>
          <p className="mt-1 font-mono text-2xl font-semibold tabular-nums text-[var(--accent)]">
            {habit.completion_pct_30d.toFixed(0)}%
          </p>
        </Panel>
        <Panel className="p-4">
          <p className="text-xs text-[var(--text-muted)]">Target</p>
          <p className="mt-1 font-mono text-2xl font-semibold tabular-nums">
            {habit.target_value} {habit.unit_label || (habit.tracking_type === "boolean" ? "check" : "")}
          </p>
        </Panel>
      </div>

      {/* Heatmap */}
      <Panel>
        <PanelHeader>
          <h2 className="text-sm font-semibold">Consistency heatmap ({days} days)</h2>
        </PanelHeader>
        <div className="p-4 flex flex-wrap gap-1">
          {habit.heatmap.map((cell) => (
            <div
              key={cell.date}
              title={`${cell.date}: ${cell.completed ? `Completed (${cell.value})` : cell.scheduled ? "Missed" : "Rest / unscheduled"}`}
              className={cn(
                "h-3.5 w-3.5 rounded-[3px]",
                cell.completed
                  ? "bg-emerald-600 dark:bg-emerald-500"
                  : cell.scheduled
                  ? "bg-[var(--border)]"
                  : "bg-[var(--surface-subtle)] opacity-50"
              )}
            />
          ))}
        </div>
      </Panel>

      {/* Weekly report chart + quick log */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel className="lg:col-span-7">
          <PanelHeader>
            <h2 className="text-sm font-semibold">Weekly completion report</h2>
          </PanelHeader>
          <div className="h-[220px] p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={habit.weekly_report} margin={{ top: 6, right: 8, left: -20, bottom: 0 }}>
                <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="week" tick={{ fontSize: 11, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)", borderRadius: "6px", fontSize: "12px" }} />
                <Bar dataKey="pct" name="Completion %" fill="#059669" radius={[4, 4, 0, 0]} maxBarSize={32} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel className="lg:col-span-5">
          <PanelHeader>
            <h2 className="text-sm font-semibold">Log today</h2>
          </PanelHeader>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              logTodayMut.mutate();
            }}
            className="p-4 space-y-3"
          >
            <Input
              type="number"
              min={0}
              step="any"
              placeholder={`Value (target ${habit.target_value})`}
              value={logVal}
              onChange={(e) => setLogVal(e.target.value)}
            />
            <Input placeholder="Optional note..." value={logNote} onChange={(e) => setLogNote(e.target.value)} />
            <Button type="submit" className="w-full" size="sm" disabled={logTodayMut.isPending}>
              Record check-in
            </Button>
          </form>
        </Panel>
      </div>

      {/* Historical log */}
      <Panel>
        <PanelHeader>
          <h2 className="text-sm font-semibold">Historical records ({habit.logs.length})</h2>
        </PanelHeader>
        <div className="divide-y divide-[var(--border)]">
          {habit.logs.length === 0 ? (
            <p className="p-6 text-center text-xs text-[var(--text-muted)]">No logs recorded yet.</p>
          ) : (
            habit.logs.slice(0, 30).map((lg) => (
              <div key={lg.id} className="flex items-center justify-between px-5 py-2.5 text-xs">
                <div className="flex items-center gap-3">
                  <span className="font-mono tabular-nums text-[var(--text-secondary)]">{lg.log_date}</span>
                  <Badge variant={lg.completed ? "emerald" : "neutral"}>
                    {lg.completed ? "Completed" : "Partial"} · {lg.value}
                  </Badge>
                  {lg.note ? <span className="text-[var(--text-muted)]">{lg.note}</span> : null}
                </div>
              </div>
            ))
          )}
        </div>
      </Panel>
    </div>
  );
}
