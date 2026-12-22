"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowDownRight, ArrowUpRight, Flame, Minus } from "lucide-react";
import React, { useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ErrorPanel, PageHeader } from "@/components/shared/states";
import { Input } from "@/components/ui/input";
import { Panel, PanelHeader, ProgressBar, Skeleton } from "@/components/ui/primitives";
import { cn, COLOR_DOT_CLASSES, COLOR_HEX } from "@/lib/utils";
import { apiRequest } from "@/lib/api-client";
import { insightsApi } from "@/services/api";
import { extendedAnalyticsApi } from "@/services/productivity-api";
import { ScreenTimePanel } from "@/features/analytics/screen-time-panel";
import type { AnalyticsRange, PeriodComparison } from "@/types/api";

const RANGES: { key: AnalyticsRange; label: string }[] = [
  { key: "7d", label: "7 days" },
  { key: "30d", label: "30 days" },
  { key: "90d", label: "90 days" },
  { key: "1y", label: "1 year" },
];

const tooltipStyle = {
  backgroundColor: "var(--surface)",
  border: "1px solid var(--border)",
  borderRadius: "6px",
  fontSize: "12px",
  color: "var(--text)",
};

function DeltaPill({ pct }: { pct: number | null }) {
  if (pct === null || pct === 0) {
    return (
      <span className="inline-flex items-center gap-0.5 text-[11px] font-mono text-[var(--text-muted)]">
        <Minus className="h-3 w-3" /> 0%
      </span>
    );
  }
  const positive = pct > 0;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-0.5 text-[11px] font-mono font-medium",
        positive ? "text-[var(--success)]" : "text-[var(--destructive)]"
      )}
    >
      {positive ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
      {Math.abs(pct).toFixed(1)}%
    </span>
  );
}

function ComparisonCard({ comp, title }: { comp: PeriodComparison; title: string }) {
  return (
    <Panel className="p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-xs font-semibold text-[var(--text)]">{title}</h3>
        <span className="text-[11px] text-[var(--text-muted)]">
          {comp.current_label} vs {comp.previous_label}
        </span>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <p className="text-[11px] text-[var(--text-muted)]">Progress updates</p>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="font-mono text-xl font-semibold tabular-nums text-[var(--text)]">
              {comp.current_entries}
            </span>
            <DeltaPill pct={comp.entries_change_pct} />
          </div>
          <p className="text-[11px] text-[var(--text-muted)] tabular-nums">
            Prior: {comp.previous_entries}
          </p>
        </div>
        <div>
          <p className="text-[11px] text-[var(--text-muted)]">Trackers completed</p>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="font-mono text-xl font-semibold tabular-nums text-[var(--text)]">
              {comp.current_completed}
            </span>
            <DeltaPill pct={comp.completed_change_pct} />
          </div>
          <p className="text-[11px] text-[var(--text-muted)] tabular-nums">
            Prior: {comp.previous_completed}
          </p>
        </div>
      </div>
    </Panel>
  );
}

export default function AnalyticsPage() {
  const [range, setRange] = useState<AnalyticsRange>("30d");
  const [mode, setMode] = useState<"productivity" | "trackers">("productivity");
  const [customFrom, setCustomFrom] = useState("");
  const [customTo, setCustomTo] = useState("");

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["analytics", range],
    queryFn: () => insightsApi.analytics(range),
    enabled: mode === "trackers",
  });

  const {
    data: ext,
    isLoading: extLoading,
    error: extError,
    refetch: refetchExt,
  } = useQuery({
    queryKey: ["analytics-extended", range, customFrom, customTo],
    queryFn: () => {
      if (customFrom && customTo) return extendedAnalyticsApi.get({ date_from: customFrom, date_to: customTo });
      const daysMap: Record<AnalyticsRange, number> = { "7d": 7, "30d": 30, "90d": 90, "1y": 365 };
      const to = new Date();
      const from = new Date(to.getTime() - (daysMap[range] - 1) * 86_400_000);
      return extendedAnalyticsApi.get({
        date_from: from.toISOString().slice(0, 10),
        date_to: to.toISOString().slice(0, 10),
      });
    },
    enabled: mode === "productivity",
  });

  const { data: energy } = useQuery({
    queryKey: ["energy-insights", range],
    queryFn: () =>
      apiRequest<{
        avg_energy: number | null;
        review_count: number;
        best_focus_window: string | null;
        focus_by_window: { morning: number; afternoon: number; evening: number };
        recommendation: string;
      }>(`/analytics/energy-insights?days=${range === "7d" ? 7 : range === "90d" ? 90 : 30}`),
    enabled: mode === "productivity",
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Analytics"
        description="Real database-backed task, habit, focus, goal, and tracker analytics."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-md border border-[var(--border)] bg-[var(--surface)] p-0.5">
              <button
                type="button"
                onClick={() => setMode("productivity")}
                className={cn(
                  "rounded px-2.5 py-1 text-xs font-medium cursor-pointer",
                  mode === "productivity" ? "bg-[var(--surface-subtle)] text-[var(--text)]" : "text-[var(--text-muted)]"
                )}
              >
                Productivity Score
              </button>
              <button
                type="button"
                onClick={() => setMode("trackers")}
                className={cn(
                  "rounded px-2.5 py-1 text-xs font-medium cursor-pointer",
                  mode === "trackers" ? "bg-[var(--surface-subtle)] text-[var(--text)]" : "text-[var(--text-muted)]"
                )}
              >
                Trackers
              </button>
            </div>
            <div className="inline-flex rounded-md border border-[var(--border)] bg-[var(--surface)] p-0.5">
              {RANGES.map((r) => (
                <button
                  key={r.key}
                  type="button"
                  onClick={() => {
                    setCustomFrom("");
                    setCustomTo("");
                    setRange(r.key);
                  }}
                  className={cn(
                    "rounded px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer",
                    !customFrom && range === r.key
                      ? "bg-[var(--accent)] text-white"
                      : "text-[var(--text-secondary)] hover:text-[var(--text)]"
                  )}
                >
                  {r.label}
                </button>
              ))}
            </div>
          </div>
        }
      />

      {mode === "productivity" ? (
        <>
          <div className="flex flex-wrap items-center gap-2 text-xs text-[var(--text-muted)]">
            <span>Custom date range:</span>
            <Input type="date" value={customFrom} onChange={(e) => setCustomFrom(e.target.value)} className="h-7 w-36 text-xs" aria-label="Custom start date" />
            <span>to</span>
            <Input type="date" value={customTo} onChange={(e) => setCustomTo(e.target.value)} className="h-7 w-36 text-xs" aria-label="Custom end date" />
          </div>

          {extError ? (
            <ErrorPanel message={extError instanceof Error ? extError.message : "Could not load analytics."} onRetry={() => refetchExt()} />
          ) : null}

          {extLoading || !ext ? (
            <div className="space-y-4">
              <Skeleton className="h-32 w-full" />
              <Skeleton className="h-64 w-full" />
            </div>
          ) : (
            <div className="space-y-5">
              {/* Transparent Productivity Score */}
              <Panel className="p-5 space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2">
                  <div>
                    <p className="text-xs font-medium text-[var(--text-muted)]">Transparent Productivity Score</p>
                    <p className="mt-1 text-xs text-[var(--text-secondary)] max-w-2xl">
                      {ext.productivity_score.explanation}
                    </p>
                  </div>
                  <p className="font-mono text-4xl font-semibold tracking-tight tabular-nums text-[var(--accent)]">
                    {ext.productivity_score.score.toFixed(1)}
                    <span className="text-base text-[var(--text-muted)]"> / 100</span>
                  </p>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                  {[
                    { label: "Tasks (40%)", val: ext.productivity_score.task_score },
                    { label: "Habits (30%)", val: ext.productivity_score.habit_score },
                    { label: "Focus (20%)", val: ext.productivity_score.focus_score },
                    { label: "Goals (10%)", val: ext.productivity_score.goal_score },
                  ].map((b) => (
                    <div key={b.label} className="space-y-1">
                      <div className="flex justify-between font-mono tabular-nums">
                        <span className="text-[var(--text-muted)] font-sans">{b.label}</span>
                        <span>{b.val.toFixed(0)}%</span>
                      </div>
                      <ProgressBar value={b.val} />
                    </div>
                  ))}
                </div>
              </Panel>

              {/* Task & Habit Charts */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                <Panel className="lg:col-span-7">
                  <PanelHeader>
                    <div>
                      <h2 className="text-sm font-semibold">Tasks completed vs overdue</h2>
                      <p className="text-xs text-[var(--text-muted)]">
                        {ext.task_analytics.completed_total}/{ext.task_analytics.total} total ({ext.task_analytics.completion_rate_pct}%)
                      </p>
                    </div>
                  </PanelHeader>
                  <div className="h-[230px] p-4">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={ext.task_analytics.series} margin={{ top: 6, right: 8, left: -24, bottom: 0 }}>
                        <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="label" tick={{ fontSize: 10, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} minTickGap={16} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} />
                        <Tooltip contentStyle={tooltipStyle} />
                        <Area type="monotone" dataKey="completed" name="Completed" stroke="#059669" fill="#059669" fillOpacity={0.14} isAnimationActive={false} />
                        <Area type="monotone" dataKey="overdue" name="Overdue" stroke="#dc2626" fill="transparent" isAnimationActive={false} />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                </Panel>

                <Panel className="lg:col-span-5">
                  <PanelHeader>
                    <div>
                      <h2 className="text-sm font-semibold">Habit weekly consistency</h2>
                      <p className="text-xs text-[var(--text-muted)]">
                        30d avg: {ext.habit_analytics.avg_consistency_30d}%
                      </p>
                    </div>
                  </PanelHeader>
                  <div className="h-[230px] p-4">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={ext.habit_analytics.weekly_consistency} margin={{ top: 6, right: 8, left: -24, bottom: 0 }}>
                        <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="label" tick={{ fontSize: 11, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} />
                        <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} />
                        <Tooltip contentStyle={tooltipStyle} />
                        <Bar dataKey="pct" name="Consistency %" fill="#059669" radius={[4, 4, 0, 0]} maxBarSize={28} isAnimationActive={false} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </Panel>
              </div>

              {/* Focus & Goals row */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                <Panel className="lg:col-span-7">
                  <PanelHeader>
                    <div>
                      <h2 className="text-sm font-semibold">Focus duration</h2>
                      <p className="text-xs text-[var(--text-muted)] font-mono tabular-nums">
                        {ext.focus_analytics.daily_minutes}m today · {ext.focus_analytics.weekly_minutes}m week · {ext.focus_analytics.monthly_minutes}m month
                      </p>
                    </div>
                  </PanelHeader>
                  <div className="h-[220px] p-4">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={ext.focus_analytics.daily_series} margin={{ top: 6, right: 8, left: -24, bottom: 0 }}>
                        <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="label" tick={{ fontSize: 10, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} minTickGap={16} />
                        <YAxis tick={{ fontSize: 10, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} />
                        <Tooltip contentStyle={tooltipStyle} />
                        <Bar dataKey="minutes" name="Focus min" fill="#7c3aed" radius={[3, 3, 0, 0]} maxBarSize={24} isAnimationActive={false} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </Panel>

                <Panel className="lg:col-span-5 p-4 space-y-3">
                  <h2 className="text-sm font-semibold">Goal & milestone progress</h2>
                  <div className="grid grid-cols-3 gap-2 text-center text-xs">
                    <div className="rounded border border-[var(--border)] p-2">
                      <p className="text-[10px] text-[var(--text-muted)]">Active</p>
                      <p className="font-mono text-lg font-semibold tabular-nums">{ext.goal_analytics.active}</p>
                    </div>
                    <div className="rounded border border-[var(--border)] p-2">
                      <p className="text-[10px] text-[var(--text-muted)]">Completed</p>
                      <p className="font-mono text-lg font-semibold tabular-nums">{ext.goal_analytics.completed}</p>
                    </div>
                    <div className="rounded border border-[var(--border)] p-2">
                      <p className="text-[10px] text-[var(--text-muted)]">Milestones</p>
                      <p className="font-mono text-lg font-semibold tabular-nums">
                        {ext.goal_analytics.milestones_completed}/{ext.goal_analytics.milestones_total}
                      </p>
                    </div>
                  </div>
                  <div className="space-y-2 pt-1">
                    {ext.goal_analytics.goals.slice(0, 4).map((g) => (
                      <div key={g.title} className="space-y-1 text-xs">
                        <div className="flex justify-between">
                          <span className="truncate font-medium">{g.title}</span>
                          <span className="font-mono tabular-nums text-[var(--text-muted)]">{Math.round(g.progress_pct)}%</span>
                        </div>
                        <ProgressBar value={g.progress_pct} />
                      </div>
                    ))}
                  </div>
                </Panel>
              </div>

              {energy ? (
                <Panel className="p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h2 className="text-sm font-semibold text-[var(--text)]">Energy vs. Focus Patterns</h2>
                      <p className="text-xs text-[var(--text-muted)]">{energy.recommendation}</p>
                    </div>
                    <span className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
                      Avg energy: {energy.avg_energy !== null ? `${energy.avg_energy}/5` : "—"} ({energy.review_count} reviews)
                    </span>
                  </div>
                  <div className="grid grid-cols-3 gap-3 text-center text-xs">
                    {(["morning", "afternoon", "evening"] as const).map((win) => (
                      <div key={win} className="rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] p-3">
                        <p className="capitalize text-[11px] text-[var(--text-muted)]">{win}</p>
                        <p className="mt-1 font-mono text-lg font-semibold tabular-nums text-[var(--text)]">
                          {energy.focus_by_window[win]}m
                        </p>
                      </div>
                    ))}
                  </div>
                </Panel>
              ) : null}
            </div>
          )}
        </>
      ) : (
        <>
          {error ? (
            <ErrorPanel
              message={error instanceof Error ? error.message : "Could not load analytics."}
              onRetry={() => refetch()}
            />
          ) : null}

          {isLoading || !data ? (
            <div className="space-y-4">
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
                {Array.from({ length: 4 }).map((_, i) => (
                  <Skeleton key={i} className="h-24" />
                ))}
              </div>
              <Skeleton className="h-72 w-full" />
            </div>
          ) : (
            <>
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
                <Panel className="px-4 py-3.5">
                  <p className="text-xs text-[var(--text-muted)]">Updates logged ({range})</p>
                  <p className="mt-1 font-mono text-2xl font-semibold tabular-nums">
                    {data.total_entries_in_range}
                  </p>
                  <p className="mt-0.5 text-[11px] text-[var(--text-muted)] tabular-nums">
                    {data.avg_daily_entries.toFixed(2)} avg / day
                  </p>
                </Panel>
                <Panel className="px-4 py-3.5">
                  <p className="text-xs text-[var(--text-muted)]">Completed ({range})</p>
                  <p
                    className={cn(
                      "mt-1 font-mono text-2xl font-semibold tabular-nums",
                      data.total_completed_in_range > 0 ? "text-[var(--success)]" : "text-[var(--text)]"
                    )}
                  >
                    {data.total_completed_in_range}
                  </p>
                  <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">Trackers reaching 100%</p>
                </Panel>
                <Panel className="px-4 py-3.5">
                  <p className="text-xs text-[var(--text-muted)]">Active streak</p>
                  <p className="mt-1 flex items-center gap-1.5 font-mono text-2xl font-semibold tabular-nums">
                    <Flame className="h-5 w-5 text-amber-500" />
                    {data.active_streak_days}d
                  </p>
                  <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">Consecutive days logged</p>
                </Panel>
                <Panel className="px-4 py-3.5">
                  <p className="text-xs text-[var(--text-muted)]">Longest streak</p>
                  <p className="mt-1 font-mono text-2xl font-semibold tabular-nums">
                    {data.longest_streak_days}d
                  </p>
                  <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">All-time record</p>
                </Panel>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <ComparisonCard comp={data.weekly_comparison} title="Weekly comparison" />
                <ComparisonCard comp={data.monthly_comparison} title="Monthly comparison" />
              </div>

              <Panel>
                <PanelHeader>
                  <div>
                    <h2 className="text-sm font-semibold text-[var(--text)]">Activity & completion trend</h2>
                    <p className="text-xs text-[var(--text-muted)]">
                      Progress entries and tracker completions over time
                    </p>
                  </div>
                </PanelHeader>
                <div className="h-[270px] p-4">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={data.completion_trend} margin={{ top: 8, right: 12, left: -20, bottom: 0 }}>
                      <defs>
                        <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="var(--accent)" stopOpacity={0.18} />
                          <stop offset="95%" stopColor="var(--accent)" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="label" tick={{ fontSize: 10, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} minTickGap={20} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Area type="monotone" dataKey="entries" name="Entries logged" stroke="var(--accent)" strokeWidth={2} fill="url(#trendFill)" isAnimationActive={false} />
                      <Area type="monotone" dataKey="completed" name="Completed" stroke="#059669" strokeWidth={1.75} fill="transparent" isAnimationActive={false} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </Panel>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                <Panel className="lg:col-span-6">
                  <PanelHeader>
                    <h2 className="text-sm font-semibold text-[var(--text)]">Productivity by weekday</h2>
                  </PanelHeader>
                  <div className="h-[230px] p-4">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={data.weekday_patterns} margin={{ top: 6, right: 8, left: -24, bottom: 0 }}>
                        <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="weekday" tick={{ fontSize: 11, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} />
                        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "var(--surface-subtle)" }} />
                        <Bar dataKey="entries" name="Entries" fill="var(--accent)" radius={[4, 4, 0, 0]} maxBarSize={32} isAnimationActive={false} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </Panel>

                <Panel className="lg:col-span-6">
                  <PanelHeader>
                    <h2 className="text-sm font-semibold text-[var(--text)]">Status distribution</h2>
                  </PanelHeader>
                  <div className="h-[230px] p-4">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={data.status_distribution} margin={{ top: 6, right: 8, left: -24, bottom: 0 }}>
                        <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="label" tick={{ fontSize: 11, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "var(--text-muted)" }} axisLine={false} tickLine={false} />
                        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "var(--surface-subtle)" }} />
                        <Bar dataKey="count" name="Trackers" radius={[4, 4, 0, 0]} maxBarSize={38} isAnimationActive={false}>
                          {data.status_distribution.map((entry) => (
                            <Cell
                              key={entry.status}
                              fill={
                                entry.status === "completed"
                                  ? "#059669"
                                  : entry.status === "in_progress"
                                  ? "#2563eb"
                                  : entry.status === "paused"
                                  ? "#d97706"
                                  : "#71717a"
                              }
                            />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </Panel>
              </div>

              <Panel className="overflow-hidden">
                <PanelHeader>
                  <h2 className="text-sm font-semibold text-[var(--text)]">Category performance</h2>
                </PanelHeader>
                {data.category_performance.length === 0 ? (
                  <p className="px-5 py-8 text-center text-xs text-[var(--text-muted)]">
                    Create trackers to compare category execution.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[var(--border)] bg-[var(--surface-subtle)]/60 text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                          <th className="px-5 py-2.5">Category</th>
                          <th className="px-4 py-2.5">Active</th>
                          <th className="px-4 py-2.5">Completed</th>
                          <th className="px-4 py-2.5">Completion rate</th>
                          <th className="px-5 py-2.5 w-52">Avg progress</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--border)]">
                        {data.category_performance.map((cat) => (
                          <tr key={cat.name}>
                            <td className="px-5 py-3 font-medium text-[var(--text)]">
                              <span className="inline-flex items-center gap-2">
                                <span
                                  className={cn(
                                    "h-2 w-2 rounded-full",
                                    COLOR_DOT_CLASSES[cat.color] || COLOR_DOT_CLASSES.slate
                                  )}
                                  style={{ backgroundColor: COLOR_HEX[cat.color] }}
                                />
                                {cat.name}
                              </span>
                            </td>
                            <td className="px-4 py-3 font-mono tabular-nums">{cat.total}</td>
                            <td className="px-4 py-3 font-mono tabular-nums">{cat.completed}</td>
                            <td className="px-4 py-3 font-mono tabular-nums">{cat.completion_pct.toFixed(1)}%</td>
                            <td className="px-5 py-3">
                              <div className="flex items-center gap-2.5">
                                <ProgressBar value={cat.avg_progress_pct} />
                                <span className="w-10 text-right font-mono tabular-nums text-[var(--text-secondary)]">
                                  {cat.avg_progress_pct.toFixed(0)}%
                                </span>
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Panel>
            </>
          )}
        </>
      )}
      <ScreenTimePanel days={range === "7d" ? 7 : range === "30d" ? 30 : 90} />
    </div>
  );
}
