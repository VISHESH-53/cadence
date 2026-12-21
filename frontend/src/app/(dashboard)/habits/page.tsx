"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Flame, Pause, Play, Plus, Repeat, Snowflake } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import React, { Suspense, useEffect, useState } from "react";
import { toast } from "sonner";
import { EmptyState, ErrorPanel, PageHeader } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Input, Label, SelectField, Textarea } from "@/components/ui/input";
import { Panel, Skeleton } from "@/components/ui/primitives";
import { cn, COLOR_DOT_CLASSES } from "@/lib/utils";
import { habitsApi } from "@/services/productivity-api";
import type { ColorToken } from "@/types/api";
import type { Habit, HabitFrequency, HabitTrackingType } from "@/types/productivity";

const WEEKDAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

function HabitsPageInner() {
  const params = useSearchParams();
  const queryClient = useQueryClient();
  const [createOpen, setCreateOpen] = useState(params.get("new") === "1");
  const [name, setName] = useState("");
  const [desc, setDesc] = useState("");
  const [color, setColor] = useState<ColorToken>("emerald");
  const [trackType, setTrackType] = useState<HabitTrackingType>("boolean");
  const [target, setTarget] = useState("1");
  const [unitLabel, setUnitLabel] = useState("");
  const [freq, setFreq] = useState<HabitFrequency>("daily");
  const [intervalDays, setIntervalDays] = useState("2");
  const [restDays, setRestDays] = useState<number[]>([]);
  const [reminderTime, setReminderTime] = useState("");

  useEffect(() => {
    if (params.get("new") === "1") setCreateOpen(true);
  }, [params]);

  const { data: habits = [], isLoading, error, refetch } = useQuery({
    queryKey: ["habits"],
    queryFn: () => habitsApi.list(true),
  });

  const invalidate = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["habits"] }),
      queryClient.invalidateQueries({ queryKey: ["my-day"] }),
      queryClient.invalidateQueries({ queryKey: ["calendar"] }),
      queryClient.invalidateQueries({ queryKey: ["analytics-extended"] }),
    ]);

  const createMut = useMutation({
    mutationFn: () =>
      habitsApi.create({
        name: name.trim(),
        description: desc || undefined,
        color,
        tracking_type: trackType,
        target_value: trackType === "boolean" ? 1 : Number(target) || 1,
        unit_label: unitLabel || undefined,
        frequency_type: freq,
        interval_days: freq === "custom_interval" ? Math.max(1, Number(intervalDays) || 2) : 1,
        rest_weekdays: restDays,
        reminder_time: reminderTime || null,
      }),
    onSuccess: () => {
      setCreateOpen(false);
      setName("");
      setDesc("");
      setRestDays([]);
      void invalidate();
      toast.success("Habit created.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not create habit."),
  });

  const logMut = useMutation({
    mutationFn: ({
      h,
      logDate,
      value,
      completed,
      is_freeze,
    }: {
      h: Habit;
      logDate: string;
      value: number;
      completed: boolean;
      is_freeze?: boolean;
    }) => habitsApi.log(h.id, { log_date: logDate, value, completed, is_freeze }),
    onSuccess: () => void invalidate(),
  });

  const pauseMut = useMutation({
    mutationFn: (h: Habit) => habitsApi.update(h.id, { is_paused: !h.is_paused }),
    onSuccess: (_r, h) => {
      void invalidate();
      toast.success(h.is_paused ? "Habit resumed." : "Habit paused.");
    },
  });

  const toggleRestDay = (idx: number) =>
    setRestDays((prev) => (prev.includes(idx) ? prev.filter((x) => x !== idx) : [...prev, idx]));

  return (
    <div className="space-y-5">
      <PageHeader
        title="Habits"
        description="Build schedule-aware consistency with rest days, numeric/duration tracking, streaks, and heatmaps."
        actions={
          <Button size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="h-3.5 w-3.5" />
            <span>New habit</span>
          </Button>
        }
      />

      {error ? (
        <ErrorPanel message={error instanceof Error ? error.message : "Could not load habits."} onRetry={() => refetch()} />
      ) : null}

      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-20 w-full" />)}
        </div>
      ) : habits.length === 0 ? (
        <EmptyState
          icon={Repeat}
          title="No habits tracked yet"
          description="Define daily, weekday, or custom-interval habits with rest days and reminders."
          action={<Button onClick={() => setCreateOpen(true)}>Create your first habit</Button>}
        />
      ) : (
        <Panel className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--border)] bg-[var(--surface-subtle)]/60 text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                  <th className="px-4 py-2.5">Habit</th>
                  {(habits[0]?.week_days || []).map((wd) => (
                    <th key={wd.date} className="px-2 py-2.5 text-center font-mono">
                      {wd.label}
                    </th>
                  ))}
                  <th className="px-3 py-2.5 text-center">Streak</th>
                  <th className="px-3 py-2.5 text-center">30d</th>
                  <th className="px-4 py-2.5 text-right">State</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {habits.map((h) => (
                  <tr key={h.id} className={cn("hover:bg-[var(--surface-hover)]/40", h.is_paused ? "opacity-60" : "")}>
                    <td className="px-4 py-3">
                      <Link href={`/habits/${h.id}`} className="inline-flex items-center gap-2 font-medium text-sm text-[var(--text)] hover:text-[var(--accent)]">
                        <span className={cn("h-2.5 w-2.5 rounded-full shrink-0", COLOR_DOT_CLASSES[h.color])} />
                        {h.name}
                      </Link>
                      <p className="text-[11px] text-[var(--text-muted)]">
                        {h.frequency_type.replace("_", " ")}
                        {h.tracking_type !== "boolean" ? ` · Target ${h.target_value} ${h.unit_label || ""}` : ""}
                        {h.reminder_time ? ` · ${h.reminder_time}` : ""}
                      </p>
                    </td>
                    {h.week_days.map((wd) => (
                      <td key={wd.date} className="px-2 py-3 text-center">
                        <button
                          type="button"
                          aria-label={`Toggle ${h.name} on ${wd.date}`}
                          onClick={() =>
                            logMut.mutate({
                              h,
                              logDate: wd.date,
                              value: wd.completed ? 0 : h.target_value,
                              completed: !wd.completed,
                            })
                          }
                          className={cn(
                            "mx-auto flex h-7 w-7 items-center justify-center rounded-md border transition-colors cursor-pointer",
                            wd.completed
                              ? "border-emerald-600 bg-emerald-600 text-white"
                              : wd.is_freeze
                              ? "border-cyan-500 bg-cyan-50 text-cyan-600 dark:bg-cyan-950/40"
                              : wd.scheduled
                              ? "border-[var(--border-strong)] bg-[var(--surface)] hover:border-[var(--accent)]"
                              : "border-dashed border-[var(--border)] bg-[var(--surface-subtle)]/50 text-[var(--text-muted)]"
                          )}
                        >
                          {wd.completed ? <Check className="h-3.5 w-3.5" /> : wd.is_freeze ? <Snowflake className="h-3.5 w-3.5" /> : null}
                        </button>
                      </td>
                    ))}
                    <td className="px-3 py-3 text-center font-mono tabular-nums">
                      <span className="inline-flex items-center gap-1 font-semibold">
                        <Flame className="h-3.5 w-3.5 text-amber-500" />
                        {h.current_streak}d
                      </span>
                    </td>
                    <td className="px-3 py-3 text-center font-mono tabular-nums text-[var(--text-secondary)]">
                      {h.completion_pct_30d.toFixed(0)}%
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        {h.is_paused ? <Badge variant="amber">Paused</Badge> : null}
                        {h.frozen_today ? <Badge variant="blue">Frozen</Badge> : null}
                        <Button
                          variant="ghost"
                          size="iconSm"
                          title={h.frozen_today ? "Unfreeze today" : "Freeze today (rest/travel day keeps streak)"}
                          aria-label={`Freeze streak today for ${h.name}`}
                          onClick={() => {
                            const todayStr = h.week_days[h.week_days.length - 1]?.date;
                            if (!todayStr) return;
                            logMut.mutate({
                              h,
                              logDate: todayStr,
                              value: 0,
                              completed: false,
                              is_freeze: !h.frozen_today,
                            });
                            toast.success(h.frozen_today ? "Freeze removed." : "Streak frozen for today (travel/rest day).");
                          }}
                        >
                          <Snowflake className={cn("h-3.5 w-3.5", h.frozen_today ? "text-cyan-600" : "")} />
                        </Button>
                        <Button
                          variant="ghost"
                          size="iconSm"
                          aria-label={h.is_paused ? `Resume ${h.name}` : `Pause ${h.name}`}
                          onClick={() => pauseMut.mutate(h)}
                        >
                          {h.is_paused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}

      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent title="New habit" description="Schedule changes never overwrite historical check-in logs." className="max-w-lg">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!name.trim()) return;
              createMut.mutate();
            }}
            className="space-y-3.5"
          >
            <div className="space-y-1.5">
              <Label htmlFor="hb-name">Habit name</Label>
              <Input id="hb-name" value={name} onChange={(e) => setName(e.target.value)} required placeholder="Read technical books" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="hb-desc">Description</Label>
              <Textarea id="hb-desc" value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Optional cue or goal..." />
            </div>
            <div className="grid grid-cols-3 gap-2.5">
              <div className="space-y-1">
                <Label>Type</Label>
                <SelectField value={trackType} onChange={(e) => setTrackType(e.target.value as HabitTrackingType)} className="text-xs">
                  <option value="boolean">Check-in</option>
                  <option value="numeric">Numeric</option>
                  <option value="duration">Duration</option>
                </SelectField>
              </div>
              {trackType !== "boolean" ? (
                <>
                  <div className="space-y-1">
                    <Label>Target</Label>
                    <Input type="number" min="1" value={target} onChange={(e) => setTarget(e.target.value)} className="text-xs" />
                  </div>
                  <div className="space-y-1">
                    <Label>Unit</Label>
                    <Input value={unitLabel} onChange={(e) => setUnitLabel(e.target.value)} placeholder={trackType === "duration" ? "min" : "pages"} className="text-xs" />
                  </div>
                </>
              ) : (
                <div className="space-y-1">
                  <Label>Color</Label>
                  <SelectField value={color} onChange={(e) => setColor(e.target.value as ColorToken)} className="text-xs">
                    {(["emerald", "blue", "violet", "amber", "rose", "cyan", "slate"] as ColorToken[]).map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </SelectField>
                </div>
              )}
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
              <div className="space-y-1">
                <Label>Frequency</Label>
                <SelectField value={freq} onChange={(e) => setFreq(e.target.value as HabitFrequency)} className="text-xs">
                  <option value="daily">Daily</option>
                  <option value="weekdays">Weekdays</option>
                  <option value="custom_interval">Every N days</option>
                </SelectField>
              </div>
              {freq === "custom_interval" ? (
                <div className="space-y-1">
                  <Label>Every (days)</Label>
                  <Input type="number" min={1} value={intervalDays} onChange={(e) => setIntervalDays(e.target.value)} className="text-xs" />
                </div>
              ) : null}
              <div className="space-y-1">
                <Label>Reminder (local)</Label>
                <Input type="time" value={reminderTime} onChange={(e) => setReminderTime(e.target.value)} className="text-xs" />
              </div>
            </div>
            <div className="space-y-1.5">
              <Label>Rest days (excluded from streaks)</Label>
              <div className="flex flex-wrap gap-1.5">
                {WEEKDAY_LABELS.map((lbl, idx) => (
                  <button
                    key={lbl}
                    type="button"
                    onClick={() => toggleRestDay(idx)}
                    className={cn(
                      "rounded border px-2.5 py-1 text-xs cursor-pointer",
                      restDays.includes(idx)
                        ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent-text)] font-medium"
                        : "border-[var(--border)] text-[var(--text-secondary)]"
                    )}
                  >
                    {lbl}
                  </button>
                ))}
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={createMut.isPending}>Create habit</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default function HabitsPage() {
  return (
    <Suspense fallback={<Skeleton className="h-96 w-full" />}>
      <HabitsPageInner />
    </Suspense>
  );
}
