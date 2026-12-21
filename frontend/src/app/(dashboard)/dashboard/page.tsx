"use client";

import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  Flame,
  ListChecks,
  Plus,
} from "lucide-react";
import Link from "next/link";
import React, { useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { EmptyState, ErrorPanel, PageHeader } from "@/components/shared/states";
import { PriorityBadge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelHeader, ProgressBar, Skeleton } from "@/components/ui/primitives";
import { useAuth } from "@/features/auth/auth-context";
import { LogProgressDialog } from "@/features/trackers/progress-dialog";
import { TrackerFormDialog } from "@/features/trackers/tracker-form-dialog";
import {
  cn,
  COLOR_DOT_CLASSES,
  formatRelative,
  formatShortDate,
} from "@/lib/utils";
import { insightsApi } from "@/services/api";
import type { Tracker } from "@/types/api";

function KpiTile({
  label,
  value,
  subtext,
  tone = "default",
}: {
  label: string;
  value: string | number;
  subtext?: string;
  tone?: "default" | "success" | "danger" | "accent";
}) {
  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-3.5">
      <p className="text-xs font-medium text-[var(--text-muted)]">{label}</p>
      <p
        className={cn(
          "mt-1.5 font-mono text-2xl font-semibold tracking-tight tabular-nums",
          tone === "success"
            ? "text-[var(--success)]"
            : tone === "danger"
            ? "text-[var(--destructive)]"
            : tone === "accent"
            ? "text-[var(--accent)]"
            : "text-[var(--text)]"
        )}
      >
        {value}
      </p>
      {subtext ? (
        <p className="mt-1 text-[11px] text-[var(--text-muted)] tabular-nums">{subtext}</p>
      ) : null}
    </div>
  );
}

const tooltipStyle = {
  backgroundColor: "var(--surface)",
  border: "1px solid var(--border)",
  borderRadius: "6px",
  fontSize: "12px",
  color: "var(--text)",
};

export default function DashboardPage() {
  const { user } = useAuth();
  const [createOpen, setCreateOpen] = useState(false);
  const [logTracker, setLogTracker] = useState<Tracker | null>(null);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["dashboard"],
    queryFn: insightsApi.dashboard,
  });

  const firstName = user?.profile.full_name.split(" ")[0] || "there";

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Welcome back, ${firstName}`}
        description="Real-time overview derived directly from your trackers and progress history."
        actions={
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" />
            <span>New tracker</span>
          </Button>
        }
      />

      {error ? (
        <ErrorPanel
          message={error instanceof Error ? error.message : "Could not load dashboard metrics."}
          onRetry={() => refetch()}
        />
      ) : null}

      {isLoading || !data ? (
        <div className="space-y-6">
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3.5">
            {Array.from({ length: 5 }).map((_, i) => (
              <Skeleton key={i} className="h-24 w-full" />
            ))}
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <Skeleton className="h-72 lg:col-span-7" />
            <Skeleton className="h-72 lg:col-span-5" />
          </div>
        </div>
      ) : (
        <>
          {/* KPI strip */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3.5">
            <KpiTile
              label="Total active"
              value={data.kpis.total_trackers}
              subtext={`${data.kpis.archived_trackers} archived`}
            />
            <KpiTile
              label="Completed"
              value={data.kpis.completed_trackers}
              subtext={`${data.kpis.completion_pct.toFixed(1)}% completion rate`}
              tone={data.kpis.completed_trackers > 0 ? "success" : "default"}
            />
            <KpiTile
              label="Pending"
              value={data.kpis.pending_trackers}
              subtext={`${data.kpis.in_progress_trackers} in progress`}
            />
            <KpiTile
              label="Overdue"
              value={data.kpis.overdue_trackers}
              subtext={data.kpis.overdue_trackers > 0 ? "Needs attention" : "All on schedule"}
              tone={data.kpis.overdue_trackers > 0 ? "danger" : "default"}
            />
            <div className="col-span-2 sm:col-span-1">
              <KpiTile
                label="Avg progress"
                value={`${data.kpis.average_progress_pct.toFixed(0)}%`}
                subtext={`${data.kpis.entries_last_7_days} updates (7d)`}
                tone="accent"
              />
            </div>
          </div>

          {data.kpis.total_trackers === 0 ? (
            <EmptyState
              icon={ListChecks}
              title="No trackers yet"
              description="Create your first tracker to start recording historical progress, monitoring deadlines, and building real analytics."
              action={
                <div className="flex flex-wrap items-center justify-center gap-2">
                  <Button onClick={() => setCreateOpen(true)}>
                    <Plus className="h-4 w-4" />
                    <span>Create your first tracker</span>
                  </Button>
                  <Button asChild variant="outline">
                    <Link href="/ai-setup">Set up everything in 1 prompt</Link>
                  </Button>
                </div>
              }
            />
          ) : (
            <>
              {/* Charts row */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                <Panel className="lg:col-span-7">
                  <PanelHeader>
                    <div>
                      <h2 className="text-sm font-semibold text-[var(--text)]">Weekly activity</h2>
                      <p className="text-xs text-[var(--text-muted)]">
                        Progress entries logged over the last 7 days
                      </p>
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] px-2 py-1 text-[11px] font-medium text-[var(--text-secondary)] tabular-nums">
                      <Flame className="h-3.5 w-3.5 text-amber-500" />
                      {data.kpis.active_streak_days}d streak
                    </div>
                  </PanelHeader>
                  <div className="h-[240px] p-4">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={data.weekly_activity} margin={{ top: 6, right: 8, left: -24, bottom: 0 }}>
                        <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                        <XAxis
                          dataKey="label"
                          tick={{ fontSize: 11, fill: "var(--text-muted)" }}
                          axisLine={false}
                          tickLine={false}
                        />
                        <YAxis
                          allowDecimals={false}
                          tick={{ fontSize: 11, fill: "var(--text-muted)" }}
                          axisLine={false}
                          tickLine={false}
                        />
                        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "var(--surface-subtle)" }} />
                        <Bar
                          dataKey="entries"
                          name="Progress updates"
                          fill="var(--accent)"
                          radius={[4, 4, 0, 0]}
                          maxBarSize={36}
                          isAnimationActive={false}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </Panel>

                <Panel className="lg:col-span-5">
                  <PanelHeader>
                    <div>
                      <h2 className="text-sm font-semibold text-[var(--text)]">Monthly progress</h2>
                      <p className="text-xs text-[var(--text-muted)]">
                        Average logged progress % (6 months)
                      </p>
                    </div>
                    <Link
                      href="/analytics"
                      className="text-xs font-medium text-[var(--accent)] hover:underline"
                    >
                      Details
                    </Link>
                  </PanelHeader>
                  <div className="h-[240px] p-4">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={data.monthly_progress} margin={{ top: 6, right: 8, left: -20, bottom: 0 }}>
                        <defs>
                          <linearGradient id="dashAvgGrad" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="var(--accent)" stopOpacity={0.18} />
                            <stop offset="95%" stopColor="var(--accent)" stopOpacity={0} />
                          </linearGradient>
                        </defs>
                        <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                        <XAxis
                          dataKey="month"
                          tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                          axisLine={false}
                          tickLine={false}
                          tickFormatter={(v: string) => v.split(" ")[0]}
                        />
                        <YAxis
                          domain={[0, 100]}
                          tick={{ fontSize: 11, fill: "var(--text-muted)" }}
                          axisLine={false}
                          tickLine={false}
                        />
                        <Tooltip contentStyle={tooltipStyle} />
                        <Area
                          type="monotone"
                          dataKey="avg_progress_pct"
                          name="Avg progress %"
                          stroke="var(--accent)"
                          strokeWidth={2}
                          fill="url(#dashAvgGrad)"
                          isAnimationActive={false}
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                </Panel>
              </div>

              {/* Lower operational grid */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                <Panel className="lg:col-span-7">
                  <PanelHeader>
                    <div className="flex items-center gap-2">
                      <CalendarClock className="h-4 w-4 text-[var(--text-muted)]" />
                      <h2 className="text-sm font-semibold text-[var(--text)]">Upcoming deadlines</h2>
                    </div>
                    <Link
                      href="/trackers"
                      className="inline-flex items-center gap-1 text-xs font-medium text-[var(--accent)] hover:underline"
                    >
                      View all
                      <ArrowRight className="h-3 w-3" />
                    </Link>
                  </PanelHeader>
                  {data.upcoming_deadlines.length === 0 ? (
                    <p className="px-5 py-8 text-center text-xs text-[var(--text-muted)]">
                      No pending trackers with deadlines scheduled.
                    </p>
                  ) : (
                    <div className="divide-y divide-[var(--border)]">
                      {data.upcoming_deadlines.map((t) => (
                        <div
                          key={t.id}
                          className="flex flex-col gap-2.5 px-5 py-3 sm:flex-row sm:items-center sm:justify-between"
                        >
                          <div className="min-w-0 flex-1 space-y-1">
                            <div className="flex items-center gap-2">
                              <Link
                                href={`/trackers/${t.id}`}
                                className="truncate text-sm font-medium text-[var(--text)] hover:text-[var(--accent)]"
                              >
                                {t.title}
                              </Link>
                              {t.is_overdue ? (
                                <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--destructive)]">
                                  <AlertTriangle className="h-3 w-3" />
                                  Overdue
                                </span>
                              ) : null}
                            </div>
                            <div className="flex flex-wrap items-center gap-2 text-[11px] text-[var(--text-muted)]">
                              <span className="tabular-nums">Due {formatShortDate(t.due_date)}</span>
                              <PriorityBadge priority={t.priority} />
                              <StatusBadge status={t.status} />
                            </div>
                          </div>
                          <div className="flex items-center gap-3 shrink-0">
                            <div className="w-24 space-y-1">
                              <div className="flex justify-between text-[11px] font-mono tabular-nums text-[var(--text-secondary)]">
                                <span>{Math.round(t.progress_pct)}%</span>
                              </div>
                              <ProgressBar
                                value={t.progress_pct}
                                tone={t.is_overdue ? "danger" : "accent"}
                              />
                            </div>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => setLogTracker(t)}
                              className="h-7 text-xs"
                            >
                              Log
                            </Button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </Panel>

                <div className="lg:col-span-5 space-y-4">
                  {/* Category progress snapshot */}
                  <Panel>
                    <PanelHeader>
                      <h2 className="text-sm font-semibold text-[var(--text)]">By category</h2>
                      <span className="text-xs text-[var(--text-muted)] tabular-nums">
                        {data.category_breakdown.length} active
                      </span>
                    </PanelHeader>
                    <div className="divide-y divide-[var(--border)] px-5 py-1">
                      {data.category_breakdown.map((cat) => (
                        <div key={cat.name} className="py-3 space-y-1.5">
                          <div className="flex items-center justify-between text-xs">
                            <span className="flex items-center gap-2 font-medium text-[var(--text)]">
                              <span
                                className={cn(
                                  "h-2 w-2 rounded-full",
                                  COLOR_DOT_CLASSES[cat.color] || COLOR_DOT_CLASSES.slate
                                )}
                              />
                              {cat.name}
                            </span>
                            <span className="font-mono text-[11px] text-[var(--text-muted)] tabular-nums">
                              {cat.completed}/{cat.total} · {cat.avg_progress_pct.toFixed(0)}%
                            </span>
                          </div>
                          <ProgressBar value={cat.avg_progress_pct} />
                        </div>
                      ))}
                    </div>
                  </Panel>

                  {/* Recent activity */}
                  <Panel>
                    <PanelHeader>
                      <h2 className="text-sm font-semibold text-[var(--text)]">Recent activity</h2>
                      <Link
                        href="/activity"
                        className="text-xs font-medium text-[var(--accent)] hover:underline"
                      >
                        Full log
                      </Link>
                    </PanelHeader>
                    <div className="divide-y divide-[var(--border)]">
                      {data.recent_activity.length === 0 ? (
                        <p className="px-5 py-6 text-center text-xs text-[var(--text-muted)]">
                          No recent events recorded.
                        </p>
                      ) : (
                        data.recent_activity.slice(0, 5).map((item) => (
                          <div key={item.id} className="flex items-start justify-between gap-3 px-5 py-2.5 text-xs">
                            <div className="flex items-start gap-2 min-w-0">
                              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
                              <span className="text-[var(--text-secondary)] truncate">{item.summary}</span>
                            </div>
                            <span className="shrink-0 text-[10px] text-[var(--text-muted)] tabular-nums">
                              {formatRelative(item.created_at)}
                            </span>
                          </div>
                        ))
                      )}
                    </div>
                  </Panel>
                </div>
              </div>
            </>
          )}
        </>
      )}

      <TrackerFormDialog open={createOpen} onOpenChange={setCreateOpen} />
      <LogProgressDialog
        open={Boolean(logTracker)}
        onOpenChange={(open) => !open && setLogTracker(null)}
        tracker={logTracker}
      />
    </div>
  );
}
