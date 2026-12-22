"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  ChevronLeft,
  ChevronRight,
  Globe,
  RotateCcw,
} from "lucide-react";
import Link from "next/link";
import React, { useState } from "react";
import {
  Bar,
  BarChart,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
} from "recharts";
import { toast } from "sonner";
import { PageHeader } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, SelectField } from "@/components/ui/input";
import { Panel, PanelHeader, Skeleton } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";
import { extensionApi, type ScreenTimeCategory } from "@/services/extension-api";

function fmtDuration(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (h > 0) return `${h}h ${m}m`;
  if (m > 0) return `${m}m`;
  return `${s}s`;
}

function shiftIsoDate(iso: string, deltaDays: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + deltaDays));
  return dt.toISOString().slice(0, 10);
}

function formatDayHeading(iso: string, todayIso: string): string {
  if (iso === todayIso) return "Today";
  if (iso === shiftIsoDate(todayIso, -1)) return "Yesterday";
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}

const CAT_COLORS: Record<ScreenTimeCategory, string> = {
  productive: "#10b981",
  neutral: "#64748b",
  distracting: "#f43f5e",
};

export default function ScreenTimePage() {
  const queryClient = useQueryClient();
  const [selectedDate, setSelectedDate] = useState<string | undefined>(undefined);

  const { data, isLoading } = useQuery({
    queryKey: ["screen-time-daily", selectedDate ?? "today"],
    queryFn: () => extensionApi.daily(selectedDate),
    refetchInterval: 60_000,
  });

  const catMut = useMutation({
    mutationFn: ({ domain, category }: { domain: string; category: ScreenTimeCategory }) =>
      extensionApi.updateDomainCategory(domain, category),
    onSuccess: (res) => {
      void queryClient.invalidateQueries({ queryKey: ["screen-time-daily"] });
      void queryClient.invalidateQueries({ queryKey: ["screen-time"] });
      toast.success(`Updated ${res.domain} → ${res.category}.`);
    },
    onError: () => toast.error("Could not update site category."),
  });

  const approveMut = useMutation({
    mutationFn: (id: string) => extensionApi.approveEvent(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["screen-time-daily"] });
      void queryClient.invalidateQueries({ queryKey: ["habits"] });
      void queryClient.invalidateQueries({ queryKey: ["tasks"] });
      void queryClient.invalidateQueries({ queryKey: ["trackers"] });
      toast.success("Auto-completion applied.");
    },
  });

  const undoMut = useMutation({
    mutationFn: (id: string) => extensionApi.undoEvent(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["screen-time-daily"] });
      void queryClient.invalidateQueries({ queryKey: ["habits"] });
      void queryClient.invalidateQueries({ queryKey: ["tasks"] });
      void queryClient.invalidateQueries({ queryKey: ["trackers"] });
      toast.success("Auto-completion undone.");
    },
  });

  const activeDate = data?.date;
  const todayIso = data?.today;
  const isToday = Boolean(activeDate && todayIso && activeDate === todayIso);

  const pieData =
    data && data.total_seconds > 0
      ? [
          { name: "Productive", key: "productive" as const, value: data.productive_seconds },
          { name: "Neutral", key: "neutral" as const, value: data.neutral_seconds },
          { name: "Distracting", key: "distracting" as const, value: data.distracting_seconds },
        ].filter((p) => p.value > 0)
      : [{ name: "No data", key: "neutral" as const, value: 1 }];

  const diffSec = data ? data.total_seconds - data.prev_day_total_seconds : 0;
  const maxDomainSec = Math.max(1, ...(data?.domains.map((d) => d.seconds_active) || [1]));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Screen Time"
        description="Daily browser activity & automated habit/task completions — Digital Wellbeing style."
        actions={
          <div className="inline-flex rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-0.5 text-xs">
            <Link
              href="/screen-time"
              className="rounded-md bg-[var(--surface)] px-3 py-1.5 font-medium text-[var(--text)] shadow-sm"
            >
              Daily Usage
            </Link>
            <Link
              href="/screen-time/setup"
              className="rounded-md px-3 py-1.5 font-medium text-[var(--text-muted)] hover:text-[var(--text)] transition-colors"
            >
              Rules &amp; Extension
            </Link>
          </div>
        }
      />

      {/* Day Switcher */}
      {activeDate && todayIso ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2">
          <div className="flex items-center gap-1.5">
            <Button
              variant="ghost"
              size="iconSm"
              aria-label="Previous day"
              onClick={() => setSelectedDate(shiftIsoDate(activeDate, -1))}
            >
              <ChevronLeft className="h-4 w-4" />
            </Button>
            <div className="min-w-[140px] text-center">
              <p className="text-sm font-semibold text-[var(--text)]">
                {formatDayHeading(activeDate, todayIso)}
              </p>
              <p className="text-[11px] font-mono text-[var(--text-muted)]">{activeDate}</p>
            </div>
            <Button
              variant="ghost"
              size="iconSm"
              aria-label="Next day"
              disabled={isToday}
              onClick={() => setSelectedDate(shiftIsoDate(activeDate, 1))}
            >
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
          <div className="flex items-center gap-2">
            <Input
              type="date"
              max={todayIso}
              value={activeDate}
              onChange={(e) => setSelectedDate(e.target.value || undefined)}
              className="h-8 w-auto text-xs font-mono"
              aria-label="Pick date"
            />
            {!isToday ? (
              <Button variant="outline" size="sm" onClick={() => setSelectedDate(undefined)}>
                Today
              </Button>
            ) : null}
          </div>
        </div>
      ) : null}

      {isLoading || !data ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <Skeleton className="h-[290px] lg:col-span-5" />
          <Skeleton className="h-[290px] lg:col-span-7" />
        </div>
      ) : (
        <>
          {/* Hero: Donut Ring + 7-Day Tap Strip */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <Panel className="lg:col-span-5 p-5 flex flex-col justify-between gap-4">
              <div className="relative h-[200px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={pieData}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={64}
                      outerRadius={86}
                      paddingAngle={data.total_seconds > 0 ? 2 : 0}
                      stroke="none"
                      isAnimationActive={false}
                    >
                      {pieData.map((entry) => (
                        <Cell
                          key={entry.name}
                          fill={data.total_seconds > 0 ? CAT_COLORS[entry.key] : "var(--border)"}
                        />
                      ))}
                    </Pie>
                    {data.total_seconds > 0 ? (
                      <Tooltip
                        formatter={(val) => fmtDuration(Number(val))}
                        wrapperStyle={{ zIndex: 20 }}
                        contentStyle={{
                          background: "var(--surface)",
                          border: "1px solid var(--border-strong)",
                          borderRadius: "6px",
                          fontSize: "12px",
                          color: "var(--text)",
                        }}
                        labelStyle={{ color: "var(--text)", fontWeight: 600 }}
                        itemStyle={{ color: "var(--text)" }}
                      />
                    ) : null}
                  </PieChart>
                </ResponsiveContainer>
                <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
                  <span className="font-mono text-2xl font-semibold tracking-tight tabular-nums text-[var(--text)]">
                    {fmtDuration(data.total_seconds)}
                  </span>
                  <span className="text-[11px] text-[var(--text-muted)]">
                    {formatDayHeading(data.date, data.today)}
                  </span>
                </div>
              </div>

              <div className="space-y-2.5">
                <div className="grid grid-cols-3 gap-2 text-center">
                  {[
                    { label: "Productive", sec: data.productive_seconds, dot: "bg-emerald-500" },
                    { label: "Neutral", sec: data.neutral_seconds, dot: "bg-slate-500" },
                    { label: "Distracting", sec: data.distracting_seconds, dot: "bg-rose-500" },
                  ].map((b) => (
                    <div
                      key={b.label}
                      className="rounded-md border border-[var(--border)] bg-[var(--surface-subtle)]/50 px-2 py-1.5"
                    >
                      <div className="flex items-center justify-center gap-1 text-[10px] text-[var(--text-muted)]">
                        <span className={cn("h-2 w-2 rounded-full", b.dot)} />
                        <span>{b.label}</span>
                      </div>
                      <p className="mt-0.5 font-mono text-xs font-semibold tabular-nums text-[var(--text)]">
                        {fmtDuration(b.sec)}
                      </p>
                    </div>
                  ))}
                </div>
                <p className="text-center text-[11px] text-[var(--text-muted)]">
                  {data.prev_day_total_seconds === 0
                    ? "No screen time logged the previous day."
                    : diffSec < 0
                    ? `${fmtDuration(Math.abs(diffSec))} less than the day before`
                    : diffSec > 0
                    ? `${fmtDuration(diffSec)} more than the day before`
                    : "Same total as the day before"}
                </p>
              </div>
            </Panel>

            {/* 7-day clickable bar strip */}
            <Panel className="lg:col-span-7 flex flex-col">
              <PanelHeader>
                <div>
                  <h2 className="text-sm font-semibold text-[var(--text)]">Daily activity</h2>
                  <p className="text-xs text-[var(--text-muted)]">
                    Tap any day to inspect its exact website breakdown.
                  </p>
                </div>
                <Badge variant={data.focus_ratio_pct >= 60 ? "emerald" : data.total_seconds > 0 ? "amber" : "neutral"}>
                  {data.focus_ratio_pct}% productive
                </Badge>
              </PanelHeader>
              <div className="h-[195px] px-3 pt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.week_strip} margin={{ top: 4, right: 8, left: 8, bottom: 0 }}>
                    <XAxis
                      dataKey="weekday_short"
                      tick={{ fontSize: 11, fill: "var(--text-muted)" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      formatter={(val) => `${val} min`}
                      labelFormatter={(_label, payload) => payload?.[0]?.payload?.date || ""}
                      wrapperStyle={{ zIndex: 20 }}
                      contentStyle={{
                        background: "var(--surface)",
                        border: "1px solid var(--border-strong)",
                        borderRadius: "6px",
                        fontSize: "12px",
                        color: "var(--text)",
                      }}
                      labelStyle={{ color: "var(--text)", fontWeight: 600 }}
                      itemStyle={{ color: "var(--text)" }}
                    />
                    <Bar
                      dataKey="total_minutes"
                      name="Active"
                      radius={[5, 5, 0, 0]}
                      maxBarSize={42}
                      isAnimationActive={false}
                      cursor="pointer"
                      onClick={(barData) => {
                        const d = (barData as { date?: string })?.date;
                        if (d) setSelectedDate(d === data.today ? undefined : d);
                      }}
                    >
                      {data.week_strip.map((pt) => (
                        <Cell
                          key={pt.date}
                          fill={pt.date === data.date ? "#2563eb" : "#52525b"}
                          fillOpacity={pt.date === data.date ? 1 : 0.45}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="grid grid-cols-7 gap-1 px-4 pb-4 pt-1">
                {data.week_strip.map((pt) => {
                  const active = pt.date === data.date;
                  return (
                    <button
                      key={pt.date}
                      type="button"
                      onClick={() => setSelectedDate(pt.date === data.today ? undefined : pt.date)}
                      className={cn(
                        "rounded-md border px-1 py-1.5 text-center transition-colors cursor-pointer",
                        active
                          ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent-text)]"
                          : "border-transparent hover:bg-[var(--surface-hover)] text-[var(--text-muted)]"
                      )}
                    >
                      <p className="text-[10px] font-medium">{pt.weekday_short}</p>
                      <p className="font-mono text-[10px] tabular-nums">
                        {pt.total_seconds > 0 ? fmtDuration(pt.total_seconds) : "—"}
                      </p>
                    </button>
                  );
                })}
              </div>
            </Panel>
          </div>

          {/* Per-website usage list for selected day */}
          <Panel>
            <PanelHeader>
              <div>
                <h2 className="text-sm font-semibold text-[var(--text)]">
                  Website breakdown · {formatDayHeading(data.date, data.today)}
                </h2>
                <p className="text-xs text-[var(--text-muted)]">
                  {data.domains.length} site(s) recorded. Change a site&apos;s category to adjust your focus score.
                </p>
              </div>
            </PanelHeader>
            {data.domains.length === 0 ? (
              <div className="p-8 text-center space-y-2">
                <Globe className="mx-auto h-6 w-6 text-[var(--text-muted)] opacity-60" />
                <p className="text-xs font-medium text-[var(--text)]">
                  No browser activity synced for {formatDayHeading(data.date, data.today)}.
                </p>
                <p className="text-[11px] text-[var(--text-muted)]">
                  Open the Cadence Chrome extension and click <strong>Sync now</strong>, or browse while connected.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-[var(--border)]">
                {data.domains.map((d) => {
                  const pct = Math.max(3, Math.round((d.seconds_active / maxDomainSec) * 100));
                  return (
                    <div
                      key={d.domain}
                      className="flex flex-wrap items-center gap-3 px-4 py-3 text-xs"
                    >
                      <div className="min-w-0 flex-1 space-y-1.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="truncate font-medium text-[var(--text)]">{d.domain}</span>
                          <span className="font-mono text-[var(--text-secondary)] tabular-nums shrink-0">
                            {fmtDuration(d.seconds_active)}{" "}
                            <span className="text-[var(--text-muted)]">({d.share_pct ?? 0}%)</span>
                          </span>
                        </div>
                        <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-subtle)]">
                          <div
                            className="h-full rounded-full"
                            style={{
                              width: `${pct}%`,
                              backgroundColor: CAT_COLORS[d.category],
                            }}
                          />
                        </div>
                      </div>
                      <SelectField
                        aria-label={`Category for ${d.domain}`}
                        value={d.category}
                        onChange={(e) =>
                          catMut.mutate({
                            domain: d.domain,
                            category: e.target.value as ScreenTimeCategory,
                          })
                        }
                        className="h-7 w-[118px] text-[11px]"
                      >
                        <option value="productive">Productive</option>
                        <option value="neutral">Neutral</option>
                        <option value="distracting">Distracting</option>
                      </SelectField>
                    </div>
                  );
                })}
              </div>
            )}
          </Panel>

          {/* That day's auto-completions */}
          <Panel>
            <PanelHeader>
              <h2 className="text-sm font-semibold text-[var(--text)]">
                Auto-completed on {formatDayHeading(data.date, data.today)} ({data.events.length})
              </h2>
            </PanelHeader>
            {data.events.length === 0 ? (
              <p className="px-4 py-5 text-xs text-[var(--text-muted)]">
                No automated LeetCode, lecture, or domain-time updates logged on this date.
              </p>
            ) : (
              <div className="divide-y divide-[var(--border)]">
                {data.events.map((ev) => (
                  <div
                    key={ev.id}
                    className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-medium text-[var(--text)]">{ev.title}</p>
                      <p className="text-[11px] font-mono text-[var(--text-muted)]">
                        {ev.trigger_type} · {ev.status}
                      </p>
                    </div>
                    <div className="flex items-center gap-1.5">
                      {ev.status === "pending" ? (
                        <Button size="sm" variant="outline" onClick={() => approveMut.mutate(ev.id)}>
                          <Check className="h-3.5 w-3.5" /> Apply
                        </Button>
                      ) : null}
                      {ev.status === "applied" ? (
                        <Button size="sm" variant="ghost" onClick={() => undoMut.mutate(ev.id)}>
                          <RotateCcw className="h-3.5 w-3.5" /> Undo
                        </Button>
                      ) : null}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </>
      )}

    </div>
  );
}
