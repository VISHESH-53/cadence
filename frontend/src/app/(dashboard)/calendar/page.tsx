"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  addDays,
  addMonths,
  addWeeks,
  endOfMonth,
  endOfWeek,
  format,
  isSameDay,
  isSameMonth,
  startOfDay,
  startOfMonth,
  startOfWeek,
  subDays,
  subMonths,
  subWeeks,
} from "date-fns";
import {
  Calendar as CalendarIcon,
  ChevronLeft,
  ChevronRight,
  Clock,
  Plus,
  Repeat,
  Trash2,
  X,
} from "lucide-react";
import React, { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { ErrorPanel, PageHeader } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Input, Label, SelectField, Textarea } from "@/components/ui/input";
import { Panel } from "@/components/ui/primitives";
import { useAuth } from "@/features/auth/auth-context";
import { cn, COLOR_DOT_CLASSES } from "@/lib/utils";
import { calendarApi, goalsApi, projectsApi, tasksApi } from "@/services/productivity-api";
import type { ColorToken } from "@/types/api";
import type { CalendarItem, RecurrenceFrequency } from "@/types/productivity";

type CalView = "day" | "week" | "month" | "agenda";

const HOURS = Array.from({ length: 17 }, (_, i) => i + 6); // 06:00 - 22:00

function formatInTz(iso: string, tz: string, opts: Intl.DateTimeFormatOptions) {
  try {
    return new Intl.DateTimeFormat("en-US", { timeZone: tz, ...opts }).format(new Date(iso));
  } catch {
    return new Intl.DateTimeFormat("en-US", opts).format(new Date(iso));
  }
}

function getLocalHourInTz(iso: string, tz: string): number {
  try {
    const parts = new Intl.DateTimeFormat("en-GB", {
      timeZone: tz,
      hour: "2-digit",
      hour12: false,
    }).formatToParts(new Date(iso));
    return Number(parts.find((p) => p.type === "hour")?.value || 0);
  } catch {
    return new Date(iso).getHours();
  }
}

function getLocalDateKeyInTz(iso: string, tz: string): string {
  try {
    return new Intl.DateTimeFormat("en-CA", {
      timeZone: tz,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).format(new Date(iso));
  } catch {
    return iso.slice(0, 10);
  }
}

const EVENT_TYPE_STYLE: Record<string, string> = {
  event: "border-l-[3px] border-l-blue-600 bg-blue-50 dark:bg-blue-950/40 text-blue-900 dark:text-blue-100",
  task: "border-l-[3px] border-l-amber-500 bg-amber-50 dark:bg-amber-950/40 text-amber-900 dark:text-amber-100",
  deadline: "border-l-[3px] border-l-rose-600 bg-rose-50 dark:bg-rose-950/40 text-rose-900 dark:text-rose-100",
  focus: "border-l-[3px] border-l-violet-600 bg-violet-50 dark:bg-violet-950/40 text-violet-900 dark:text-violet-100",
  milestone: "border-l-[3px] border-l-cyan-600 bg-cyan-50 dark:bg-cyan-950/40 text-cyan-900 dark:text-cyan-100",
  habit: "border-l-[3px] border-l-emerald-600 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-900 dark:text-emerald-100",
};

function toLocalDatetimeInput(d: Date): string {
  return format(d, "yyyy-MM-dd'T'HH:mm");
}

export default function CalendarPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const tz = user?.profile.timezone || "UTC";

  const [view, setView] = useState<CalView>("week");
  const [cursorDate, setCursorDate] = useState<Date>(() => new Date());
  const [layers, setLayers] = useState({
    include_tasks: true,
    include_habits: true,
    include_focus: true,
    include_milestones: true,
  });

  const [selectedItem, setSelectedItem] = useState<CalendarItem | null>(null);
  const [dragging, setDragging] = useState<CalendarItem | null>(null);
  const [eventModalOpen, setEventModalOpen] = useState(false);
  const [editingEventId, setEditingEventId] = useState<string | null>(null);

  // Event form state
  const [evTitle, setEvTitle] = useState("");
  const [evDesc, setEvDesc] = useState("");
  const [evStart, setEvStart] = useState("");
  const [evEnd, setEvEnd] = useState("");
  const [evColor, setEvColor] = useState<ColorToken>("blue");
  const [evAllDay, setEvAllDay] = useState(false);
  const [evReminder, setEvReminder] = useState("15");
  const [evTaskId, setEvTaskId] = useState("");
  const [evProjectId, setEvProjectId] = useState("");
  const [evGoalId, setEvGoalId] = useState("");
  const [evRecurFreq, setEvRecurFreq] = useState<"" | RecurrenceFrequency>("");
  const [evRecurInterval, setEvRecurInterval] = useState("1");
  const [evRecurUntil, setEvRecurUntil] = useState("");

  const range = useMemo(() => {
    if (view === "day") {
      return { start: startOfDay(cursorDate), end: addDays(startOfDay(cursorDate), 1) };
    }
    if (view === "week") {
      const s = startOfWeek(cursorDate, { weekStartsOn: 1 });
      return { start: s, end: addDays(s, 7) };
    }
    if (view === "month") {
      const ms = startOfWeek(startOfMonth(cursorDate), { weekStartsOn: 1 });
      const me = endOfWeek(endOfMonth(cursorDate), { weekStartsOn: 1 });
      return { start: ms, end: addDays(me, 1) };
    }
    return { start: startOfDay(cursorDate), end: addDays(startOfDay(cursorDate), 30) };
  }, [view, cursorDate]);

  const { data: items = [], isLoading, error, refetch } = useQuery({
    queryKey: ["calendar", range.start.toISOString(), range.end.toISOString(), layers],
    queryFn: () =>
      calendarApi.feed({
        start: range.start.toISOString(),
        end: range.end.toISOString(),
        ...layers,
      }),
  });

  const { data: tasksPage } = useQuery({
    queryKey: ["tasks", "selector"],
    queryFn: () => tasksApi.list({ view: "active", page_size: 100 }),
    enabled: eventModalOpen,
  });
  const { data: projects = [] } = useQuery({
    queryKey: ["projects"],
    queryFn: () => projectsApi.list(false),
    enabled: eventModalOpen,
  });
  const { data: goals = [] } = useQuery({
    queryKey: ["goals"],
    queryFn: goalsApi.list,
    enabled: eventModalOpen,
  });

  const shiftDate = (dir: -1 | 1) => {
    setCursorDate((prev) => {
      if (view === "day") return dir === 1 ? addDays(prev, 1) : subDays(prev, 1);
      if (view === "week") return dir === 1 ? addWeeks(prev, 1) : subWeeks(prev, 1);
      if (view === "month") return dir === 1 ? addMonths(prev, 1) : subMonths(prev, 1);
      return dir === 1 ? addDays(prev, 14) : subDays(prev, 14);
    });
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (["INPUT", "TEXTAREA", "SELECT"].includes((e.target as HTMLElement)?.tagName || "")) return;
      if (e.key === "ArrowLeft") shiftDate(-1);
      else if (e.key === "ArrowRight") shiftDate(1);
      else if (e.key.toLowerCase() === "t") setCursorDate(new Date());
      else if (e.key.toLowerCase() === "d") setView("day");
      else if (e.key.toLowerCase() === "w") setView("week");
      else if (e.key.toLowerCase() === "m") setView("month");
      else if (e.key.toLowerCase() === "a") setView("agenda");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const openCreateAt = (slotStart: Date) => {
    setEditingEventId(null);
    setEvTitle("");
    setEvDesc("");
    setEvStart(toLocalDatetimeInput(slotStart));
    setEvEnd(toLocalDatetimeInput(new Date(slotStart.getTime() + 60 * 60 * 1000)));
    setEvColor("blue");
    setEvAllDay(false);
    setEvReminder("15");
    setEvTaskId("");
    setEvProjectId("");
    setEvGoalId("");
    setEvRecurFreq("");
    setEvRecurInterval("1");
    setEvRecurUntil("");
    setEventModalOpen(true);
  };

  const openEditEvent = (item: CalendarItem) => {
    setSelectedItem(null);
    setEditingEventId(item.source_id);
    setEvTitle(item.title);
    setEvDesc(item.description || "");
    setEvStart(toLocalDatetimeInput(new Date(item.start_at)));
    setEvEnd(toLocalDatetimeInput(new Date(item.end_at)));
    setEvColor(item.color);
    setEvAllDay(item.all_day);
    setEvTaskId(item.task_id || "");
    setEvProjectId(item.project_id || "");
    setEvGoalId(item.goal_id || "");
    setEvRecurFreq(item.recurrence?.frequency || "");
    setEvRecurInterval(String(item.recurrence?.interval || 1));
    setEvRecurUntil(item.recurrence?.until_date || "");
    setEventModalOpen(true);
  };

  const saveEventMut = useMutation({
    mutationFn: async () => {
      const startIso = new Date(evStart).toISOString();
      const endIso = new Date(evEnd).toISOString();
      if (editingEventId) {
        return calendarApi.updateEvent(editingEventId, {
          title: evTitle.trim(),
          description: evDesc,
          color: evColor,
          start_at: startIso,
          end_at: endIso,
          all_day: evAllDay,
          reminder_minutes_before: evReminder ? Number(evReminder) : null,
          task_id: evTaskId || null,
          clear_task: !evTaskId,
          project_id: evProjectId || null,
          clear_project: !evProjectId,
        });
      }
      return calendarApi.createEvent({
        title: evTitle.trim(),
        description: evDesc || undefined,
        color: evColor,
        start_at: startIso,
        end_at: endIso,
        all_day: evAllDay,
        reminder_minutes_before: evReminder ? Number(evReminder) : null,
        task_id: evTaskId || null,
        project_id: evProjectId || null,
        goal_id: evGoalId || null,
        recurrence: evRecurFreq
          ? {
              frequency: evRecurFreq,
              interval: Math.max(1, Number(evRecurInterval) || 1),
              until_date: evRecurUntil || null,
            }
          : null,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["calendar"] });
      queryClient.invalidateQueries({ queryKey: ["my-day"] });
      setEventModalOpen(false);
      toast.success(editingEventId ? "Event updated." : "Event created.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not save event."),
  });

  const deleteEventMut = useMutation({
    mutationFn: (id: string) => calendarApi.deleteEvent(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["calendar"] });
      queryClient.invalidateQueries({ queryKey: ["my-day"] });
      setSelectedItem(null);
      toast.success("Event deleted.");
    },
  });

  const rescheduleDrop = async (targetDate: Date, targetHour?: number) => {
    if (!dragging) return;
    const item = dragging;
    setDragging(null);
    const oldStart = new Date(item.start_at);
    const oldEnd = new Date(item.end_at);
    const durationMs = Math.max(30 * 60_000, oldEnd.getTime() - oldStart.getTime());
    const nextStart = new Date(targetDate);
    nextStart.setHours(targetHour ?? oldStart.getHours(), targetHour !== undefined ? 0 : oldStart.getMinutes(), 0, 0);
    const nextEnd = new Date(nextStart.getTime() + durationMs);

    try {
      if (item.source_type === "event") {
        await calendarApi.updateEvent(item.source_id, {
          start_at: nextStart.toISOString(),
          end_at: nextEnd.toISOString(),
        });
      } else if (item.source_type === "task_scheduled") {
        await tasksApi.update(item.source_id, {
          scheduled_start: nextStart.toISOString(),
          scheduled_end: nextEnd.toISOString(),
        });
      } else if (item.source_type === "task_deadline") {
        await tasksApi.update(item.source_id, {
          due_at: nextStart.toISOString(),
        });
      } else {
        return;
      }
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["calendar"] }),
        queryClient.invalidateQueries({ queryKey: ["tasks"] }),
        queryClient.invalidateQueries({ queryKey: ["my-day"] }),
      ]);
      toast.success(`Rescheduled "${item.title}".`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not reschedule item.");
    }
  };

  const itemsByDay = useMemo(() => {
    const map: Record<string, CalendarItem[]> = {};
    for (const item of items) {
      const key = getLocalDateKeyInTz(item.start_at, tz);
      (map[key] ||= []).push(item);
    }
    return map;
  }, [items, tz]);

  const headerLabel = useMemo(() => {
    if (view === "day") return format(cursorDate, "EEEE, MMMM d, yyyy");
    if (view === "week") {
      const s = startOfWeek(cursorDate, { weekStartsOn: 1 });
      const e = addDays(s, 6);
      return `${format(s, "MMM d")} – ${format(e, "MMM d, yyyy")}`;
    }
    if (view === "month") return format(cursorDate, "MMMM yyyy");
    return `Next 30 days from ${format(cursorDate, "MMM d, yyyy")}`;
  }, [view, cursorDate]);

  const weekDays = useMemo(() => {
    const s = startOfWeek(cursorDate, { weekStartsOn: 1 });
    return Array.from({ length: 7 }, (_, i) => addDays(s, i));
  }, [cursorDate]);

  const monthDays = useMemo(() => {
    const s = startOfWeek(startOfMonth(cursorDate), { weekStartsOn: 1 });
    const e = endOfWeek(endOfMonth(cursorDate), { weekStartsOn: 1 });
    const days: Date[] = [];
    let d = s;
    while (d <= e) {
      days.push(d);
      d = addDays(d, 1);
    }
    return days;
  }, [cursorDate]);

  const renderChip = (item: CalendarItem) => (
    <button
      key={item.uid}
      type="button"
      draggable={item.draggable}
      onDragStart={() => setDragging(item)}
      onDragEnd={() => setDragging(null)}
      onClick={(e) => {
        e.stopPropagation();
        setSelectedItem(item);
      }}
      className={cn(
        "w-full truncate rounded px-1.5 py-0.5 text-left text-[11px] font-medium transition-opacity hover:opacity-85 cursor-pointer",
        EVENT_TYPE_STYLE[item.event_type] || EVENT_TYPE_STYLE.event,
        item.is_completed ? "line-through opacity-60" : ""
      )}
    >
      <span className="inline-flex items-center gap-1 truncate">
        {item.is_recurring ? <Repeat className="h-2.5 w-2.5 shrink-0" /> : null}
        {!item.all_day ? (
          <span className="font-mono text-[10px] opacity-80">
            {formatInTz(item.start_at, tz, { hour: "2-digit", minute: "2-digit", hour12: false })}
          </span>
        ) : null}
        <span className="truncate">{item.title}</span>
      </span>
    </button>
  );

  return (
    <div className="space-y-4">
      <PageHeader
        title="Calendar"
        description={`${headerLabel} · Timezone: ${tz}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex items-center rounded-md border border-[var(--border)] bg-[var(--surface)]">
              <Button variant="ghost" size="iconSm" aria-label="Previous period" onClick={() => shiftDate(-1)}>
                <ChevronLeft className="h-4 w-4" />
              </Button>
              <Button variant="ghost" size="sm" className="h-8 text-xs px-2.5" onClick={() => setCursorDate(new Date())}>
                Today
              </Button>
              <Button variant="ghost" size="iconSm" aria-label="Next period" onClick={() => shiftDate(1)}>
                <ChevronRight className="h-4 w-4" />
              </Button>
            </div>

            <div className="inline-flex rounded-md border border-[var(--border)] bg-[var(--surface)] p-0.5">
              {(["day", "week", "month", "agenda"] as const).map((v) => (
                <button
                  key={v}
                  type="button"
                  onClick={() => setView(v)}
                  className={cn(
                    "rounded px-2.5 py-1 text-xs font-medium capitalize cursor-pointer",
                    view === v
                      ? "bg-[var(--accent)] text-white"
                      : "text-[var(--text-secondary)] hover:text-[var(--text)]"
                  )}
                >
                  {v}
                </button>
              ))}
            </div>

            <Button size="sm" onClick={() => openCreateAt(new Date())}>
              <Plus className="h-3.5 w-3.5" />
              <span>New event</span>
            </Button>
          </div>
        }
      />

      {/* Layer filters & legend */}
      <div className="flex flex-wrap items-center gap-2 text-xs">
        {(
          [
            { key: "include_tasks", label: "Tasks & Deadlines", dot: "bg-amber-500" },
            { key: "include_habits", label: "Habits", dot: "bg-emerald-600" },
            { key: "include_focus", label: "Focus Sessions", dot: "bg-violet-600" },
            { key: "include_milestones", label: "Milestones & Goals", dot: "bg-cyan-600" },
          ] as const
        ).map((l) => (
          <button
            key={l.key}
            type="button"
            onClick={() => setLayers((prev) => ({ ...prev, [l.key]: !prev[l.key] }))}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 transition-colors cursor-pointer",
              layers[l.key]
                ? "border-[var(--border-strong)] bg-[var(--surface)] text-[var(--text)]"
                : "border-[var(--border)] bg-transparent text-[var(--text-muted)] opacity-60"
            )}
          >
            <span className={cn("h-2 w-2 rounded-full", l.dot)} />
            {l.label}
          </button>
        ))}
        <span className="ml-auto hidden sm:inline text-[11px] text-[var(--text-muted)]">
          Drag events or tasks to reschedule · Keys: ← → T D W M A
        </span>
      </div>

      {error ? (
        <ErrorPanel
          message={error instanceof Error ? error.message : "Could not load calendar."}
          onRetry={() => refetch()}
        />
      ) : null}

      <div className="flex gap-4 items-start">
        <Panel className="flex-1 min-w-0 overflow-hidden">
          {isLoading ? (
            <div className="p-10 text-center text-xs text-[var(--text-muted)]">Loading calendar...</div>
          ) : view === "month" ? (
            <div className="overflow-x-auto">
              <div className="min-w-[680px]">
                <div className="grid grid-cols-7 border-b border-[var(--border)] bg-[var(--surface-subtle)]/60 text-center text-[11px] font-medium text-[var(--text-muted)]">
                  {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => (
                    <div key={d} className="py-2">{d}</div>
                  ))}
                </div>
                <div className="grid grid-cols-7 divide-x divide-y divide-[var(--border)]">
                  {monthDays.map((day) => {
                    const key = format(day, "yyyy-MM-dd");
                    const dayItems = itemsByDay[key] || [];
                    const isToday = isSameDay(day, new Date());
                    return (
                      <div
                        key={key}
                        onDragOver={(e) => e.preventDefault()}
                        onDrop={() => void rescheduleDrop(day)}
                        onClick={() => openCreateAt(new Date(day.getFullYear(), day.getMonth(), day.getDate(), 9, 0))}
                        className={cn(
                          "min-h-[108px] p-1.5 space-y-1 cursor-pointer hover:bg-[var(--surface-hover)]/40",
                          !isSameMonth(day, cursorDate) ? "bg-[var(--surface-subtle)]/30 opacity-60" : ""
                        )}
                      >
                        <div className="flex items-center justify-between">
                          <span
                            className={cn(
                              "inline-flex h-5 w-5 items-center justify-center rounded-full font-mono text-[11px] tabular-nums",
                              isToday ? "bg-[var(--accent)] text-white font-semibold" : "text-[var(--text-secondary)]"
                            )}
                          >
                            {format(day, "d")}
                          </span>
                        </div>
                        <div className="space-y-0.5">
                          {dayItems.slice(0, 3).map(renderChip)}
                          {dayItems.length > 3 ? (
                            <p className="px-1 text-[10px] text-[var(--text-muted)]">
                              +{dayItems.length - 3} more
                            </p>
                          ) : null}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          ) : view === "agenda" ? (
            <div className="divide-y divide-[var(--border)]">
              {items.length === 0 ? (
                <p className="p-10 text-center text-xs text-[var(--text-muted)]">
                  Nothing scheduled in this period. Click any date or &ldquo;New event&rdquo; to plan.
                </p>
              ) : (
                items.map((item) => (
                  <button
                    key={item.uid}
                    type="button"
                    onClick={() => setSelectedItem(item)}
                    className="flex w-full items-center justify-between gap-4 px-5 py-3 text-left hover:bg-[var(--surface-hover)]/50 cursor-pointer"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <span className={cn("h-2.5 w-2.5 rounded-full shrink-0", COLOR_DOT_CLASSES[item.color])} />
                      <div className="min-w-0">
                        <p className={cn("truncate text-sm font-medium", item.is_completed ? "line-through text-[var(--text-muted)]" : "text-[var(--text)]")}>
                          {item.title}
                        </p>
                        <p className="text-[11px] text-[var(--text-muted)] capitalize">
                          {item.event_type} {item.is_recurring ? "· Recurring" : ""}
                        </p>
                      </div>
                    </div>
                    <span className="shrink-0 font-mono text-xs text-[var(--text-secondary)] tabular-nums">
                      {formatInTz(item.start_at, tz, { weekday: "short", month: "short", day: "numeric" })}
                      {!item.all_day ? ` · ${formatInTz(item.start_at, tz, { hour: "2-digit", minute: "2-digit", hour12: false })}` : " · All day"}
                    </span>
                  </button>
                ))
              )}
            </div>
          ) : (
            /* Day or Week time-slot grid */
            <div className="overflow-x-auto">
              <div className={cn("min-w-[680px]", view === "day" ? "min-w-[320px]" : "")}>
                <div
                  className={cn(
                    "grid border-b border-[var(--border)] bg-[var(--surface-subtle)]/60",
                    view === "day" ? "grid-cols-[56px_1fr]" : "grid-cols-[56px_repeat(7,1fr)]"
                  )}
                >
                  <div className="py-2 text-center text-[10px] text-[var(--text-muted)]">{tz.split("/").pop()}</div>
                  {(view === "day" ? [cursorDate] : weekDays).map((day) => {
                    const isToday = isSameDay(day, new Date());
                    return (
                      <div key={day.toISOString()} className="border-l border-[var(--border)] py-2 text-center">
                        <p className="text-[11px] text-[var(--text-muted)]">{format(day, "EEE")}</p>
                        <p
                          className={cn(
                            "mx-auto mt-0.5 inline-flex h-6 w-6 items-center justify-center rounded-full font-mono text-xs tabular-nums",
                            isToday ? "bg-[var(--accent)] text-white font-semibold" : "text-[var(--text)]"
                          )}
                        >
                          {format(day, "d")}
                        </p>
                      </div>
                    );
                  })}
                </div>

                {/* All-day row */}
                <div
                  className={cn(
                    "grid border-b border-[var(--border)]",
                    view === "day" ? "grid-cols-[56px_1fr]" : "grid-cols-[56px_repeat(7,1fr)]"
                  )}
                >
                  <div className="p-1.5 text-[10px] text-[var(--text-muted)] text-right">All day</div>
                  {(view === "day" ? [cursorDate] : weekDays).map((day) => {
                    const key = format(day, "yyyy-MM-dd");
                    const allDayItems = (itemsByDay[key] || []).filter((i) => i.all_day);
                    return (
                      <div
                        key={`ad-${key}`}
                        onDragOver={(e) => e.preventDefault()}
                        onDrop={() => void rescheduleDrop(day)}
                        className="min-h-[32px] border-l border-[var(--border)] p-1 space-y-0.5"
                      >
                        {allDayItems.map(renderChip)}
                      </div>
                    );
                  })}
                </div>

                {/* Hourly slots */}
                <div className="divide-y divide-[var(--border)]">
                  {HOURS.map((hour) => (
                    <div
                      key={hour}
                      className={cn(
                        "grid min-h-[52px]",
                        view === "day" ? "grid-cols-[56px_1fr]" : "grid-cols-[56px_repeat(7,1fr)]"
                      )}
                    >
                      <div className="pr-2 pt-1 text-right font-mono text-[10px] text-[var(--text-muted)] tabular-nums">
                        {String(hour).padStart(2, "0")}:00
                      </div>
                      {(view === "day" ? [cursorDate] : weekDays).map((day) => {
                        const key = format(day, "yyyy-MM-dd");
                        const slotItems = (itemsByDay[key] || []).filter(
                          (i) => !i.all_day && getLocalHourInTz(i.start_at, tz) === hour
                        );
                        return (
                          <div
                            key={`${key}-${hour}`}
                            onDragOver={(e) => e.preventDefault()}
                            onDrop={() => void rescheduleDrop(day, hour)}
                            onClick={() => openCreateAt(new Date(day.getFullYear(), day.getMonth(), day.getDate(), hour, 0))}
                            className="border-l border-[var(--border)] p-0.5 space-y-0.5 hover:bg-[var(--accent-soft)]/30 cursor-pointer"
                          >
                            {slotItems.map(renderChip)}
                          </div>
                        );
                      })}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </Panel>

        {/* Event Detail Drawer */}
        {selectedItem ? (
          <Panel className="hidden lg:block w-[300px] shrink-0 p-4 space-y-4 sticky top-20">
            <div className="flex items-start justify-between gap-2">
              <div>
                <Badge variant="neutral" className="capitalize mb-1.5">
                  {selectedItem.event_type}
                </Badge>
                <h3 className="text-sm font-semibold text-[var(--text)]">{selectedItem.title}</h3>
              </div>
              <button
                type="button"
                onClick={() => setSelectedItem(null)}
                aria-label="Close detail drawer"
                className="rounded p-1 text-[var(--text-muted)] hover:text-[var(--text)] cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="space-y-1.5 text-xs text-[var(--text-secondary)]">
              <p className="flex items-center gap-1.5 font-mono tabular-nums">
                <CalendarIcon className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                {formatInTz(selectedItem.start_at, tz, { weekday: "short", month: "short", day: "numeric", year: "numeric" })}
              </p>
              {!selectedItem.all_day ? (
                <p className="flex items-center gap-1.5 font-mono tabular-nums">
                  <Clock className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                  {formatInTz(selectedItem.start_at, tz, { hour: "2-digit", minute: "2-digit" })} –{" "}
                  {formatInTz(selectedItem.end_at, tz, { hour: "2-digit", minute: "2-digit" })}
                </p>
              ) : null}
              {selectedItem.is_recurring ? (
                <p className="flex items-center gap-1.5 text-[var(--accent)]">
                  <Repeat className="h-3.5 w-3.5" />
                  Recurring schedule
                </p>
              ) : null}
            </div>
            {selectedItem.description ? (
              <p className="text-xs leading-relaxed text-[var(--text-secondary)] border-t border-[var(--border)] pt-3">
                {selectedItem.description}
              </p>
            ) : null}
            {selectedItem.source_type === "event" ? (
              <div className="flex gap-2 border-t border-[var(--border)] pt-3">
                <Button variant="outline" size="sm" className="flex-1" onClick={() => openEditEvent(selectedItem)}>
                  Edit
                </Button>
                <Button
                  variant="destructiveOutline"
                  size="iconSm"
                  aria-label="Delete event"
                  onClick={() => deleteEventMut.mutate(selectedItem.source_id)}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </div>
            ) : null}
          </Panel>
        ) : null}
      </div>

      {/* Create / Edit Event Modal */}
      <Dialog open={eventModalOpen} onOpenChange={setEventModalOpen}>
        <DialogContent
          title={editingEventId ? "Edit event" : "New calendar event"}
          description={`Times interpreted in your timezone (${tz}).`}
          className="max-w-lg"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!evTitle.trim()) return;
              saveEventMut.mutate();
            }}
            className="space-y-3.5"
          >
            <div className="space-y-1.5">
              <Label htmlFor="ev-title">Title</Label>
              <Input id="ev-title" value={evTitle} onChange={(e) => setEvTitle(e.target.value)} required placeholder="Architecture review" />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="ev-start">Start</Label>
                <Input id="ev-start" type="datetime-local" value={evStart} onChange={(e) => setEvStart(e.target.value)} required />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="ev-end">End</Label>
                <Input id="ev-end" type="datetime-local" value={evEnd} onChange={(e) => setEvEnd(e.target.value)} required />
              </div>
            </div>
            <div className="grid grid-cols-3 gap-2.5">
              <div className="space-y-1.5">
                <Label htmlFor="ev-color">Color</Label>
                <SelectField id="ev-color" value={evColor} onChange={(e) => setEvColor(e.target.value as ColorToken)}>
                  {(["blue", "emerald", "amber", "rose", "violet", "cyan", "slate"] as ColorToken[]).map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </SelectField>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="ev-rem">Reminder (min)</Label>
                <Input id="ev-rem" type="number" min={0} value={evReminder} onChange={(e) => setEvReminder(e.target.value)} />
              </div>
              <div className="flex items-end pb-2">
                <label className="flex items-center gap-2 text-xs cursor-pointer">
                  <input type="checkbox" checked={evAllDay} onChange={(e) => setEvAllDay(e.target.checked)} />
                  All day
                </label>
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="ev-desc">Description</Label>
              <Textarea id="ev-desc" value={evDesc} onChange={(e) => setEvDesc(e.target.value)} placeholder="Agenda or notes..." />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              <SelectField aria-label="Link task" value={evTaskId} onChange={(e) => setEvTaskId(e.target.value)} className="text-xs">
                <option value="">No task link</option>
                {(tasksPage?.items || []).map((t) => (
                  <option key={t.id} value={t.id}>{t.title}</option>
                ))}
              </SelectField>
              <SelectField aria-label="Link project" value={evProjectId} onChange={(e) => setEvProjectId(e.target.value)} className="text-xs">
                <option value="">No project link</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </SelectField>
              <SelectField aria-label="Link goal" value={evGoalId} onChange={(e) => setEvGoalId(e.target.value)} className="text-xs">
                <option value="">No goal link</option>
                {goals.map((g) => (
                  <option key={g.id} value={g.id}>{g.title}</option>
                ))}
              </SelectField>
            </div>
            {!editingEventId ? (
              <div className="grid grid-cols-3 gap-2.5 border-t border-[var(--border)] pt-3">
                <SelectField aria-label="Recurrence" value={evRecurFreq} onChange={(e) => setEvRecurFreq(e.target.value as "" | RecurrenceFrequency)} className="text-xs">
                  <option value="">Does not repeat</option>
                  <option value="daily">Daily</option>
                  <option value="weekdays">Weekdays</option>
                  <option value="weekly">Weekly</option>
                  <option value="monthly">Monthly</option>
                  <option value="yearly">Yearly</option>
                </SelectField>
                {evRecurFreq ? (
                  <>
                    <Input type="number" min={1} value={evRecurInterval} onChange={(e) => setEvRecurInterval(e.target.value)} placeholder="Every N" className="text-xs" />
                    <Input type="date" value={evRecurUntil} onChange={(e) => setEvRecurUntil(e.target.value)} className="text-xs" />
                  </>
                ) : null}
              </div>
            ) : null}
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" onClick={() => setEventModalOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={saveEventMut.isPending}>
                {editingEventId ? "Save event" : "Create event"}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
