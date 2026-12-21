"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ArchiveRestore,
  ArrowLeft,
  Calendar,
  Pencil,
  Trash2,
  TrendingUp,
} from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import React, { useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { toast } from "sonner";
import { ConfirmDialog, ErrorPanel } from "@/components/shared/states";
import { Badge, PriorityBadge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, PanelHeader, ProgressBar, Skeleton } from "@/components/ui/primitives";
import { useAuth } from "@/features/auth/auth-context";
import { LogProgressDialog } from "@/features/trackers/progress-dialog";
import { TrackerFormDialog } from "@/features/trackers/tracker-form-dialog";
import {
  cn,
  COLOR_DOT_CLASSES,
  formatDateTime,
  formatMetricValue,
  formatShortDate,
} from "@/lib/utils";
import { trackersApi } from "@/services/api";

export default function TrackerDetailPage() {
  const { user } = useAuth();
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [editOpen, setEditOpen] = useState(false);
  const [logOpen, setLogOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);

  const { data: tracker, isLoading, error, refetch } = useQuery({
    queryKey: ["tracker", id],
    queryFn: () => trackersApi.get(id),
    enabled: Boolean(id),
  });

  const { data: history } = useQuery({
    queryKey: ["progress", id],
    queryFn: () => trackersApi.progressHistory(id, 1, 50),
    enabled: Boolean(id),
  });

  const invalidate = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["tracker", id] }),
      queryClient.invalidateQueries({ queryKey: ["progress", id] }),
      queryClient.invalidateQueries({ queryKey: ["trackers"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
      queryClient.invalidateQueries({ queryKey: ["analytics"] }),
      queryClient.invalidateQueries({ queryKey: ["activity"] }),
    ]);

  const archiveMut = useMutation({
    mutationFn: () =>
      tracker?.is_archived ? trackersApi.restore(id) : trackersApi.archive(id),
    onSuccess: () => {
      void invalidate();
      toast.success(tracker?.is_archived ? "Tracker restored." : "Tracker archived.");
    },
  });

  const deleteMut = useMutation({
    mutationFn: () => trackersApi.delete(id, false),
    onSuccess: () => {
      void invalidate();
      toast.success("Tracker deleted.");
      router.replace("/trackers");
    },
  });

  const deleteEntryMut = useMutation({
    mutationFn: (entryId: string) => trackersApi.deleteProgressEntry(id, entryId),
    onSuccess: () => {
      void invalidate();
      toast.success("Entry removed and progress recalculated.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not remove entry."),
  });

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-44 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (error || !tracker) {
    return (
      <div className="space-y-4">
        <Link
          href="/trackers"
          className="inline-flex items-center gap-1.5 text-xs text-[var(--text-muted)] hover:text-[var(--text)]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to trackers
        </Link>
        <ErrorPanel
          title="Tracker unavailable"
          message={error instanceof Error ? error.message : "This tracker could not be found."}
          onRetry={() => refetch()}
        />
      </div>
    );
  }

  const chartData = [...(history?.items || [])]
    .reverse()
    .map((e) => ({ date: e.entry_date, progress_pct: e.progress_pct, value: e.recorded_value }));

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-2">
          <Link
            href="/trackers"
            className="inline-flex items-center gap-1.5 text-xs text-[var(--text-muted)] hover:text-[var(--text)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to trackers
          </Link>
          <h1 className="text-xl font-semibold tracking-tight text-[var(--text)]">
            {tracker.title}
          </h1>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={tracker.status} />
            <PriorityBadge priority={tracker.priority} />
            {tracker.category ? (
              <Badge variant="neutral">
                <span
                  className={cn(
                    "h-1.5 w-1.5 rounded-full",
                    COLOR_DOT_CLASSES[tracker.category.color]
                  )}
                />
                {tracker.category.name}
              </Badge>
            ) : null}
            {tracker.due_date ? (
              <span
                className={cn(
                  "inline-flex items-center gap-1 text-xs tabular-nums",
                  tracker.is_overdue ? "text-[var(--destructive)] font-medium" : "text-[var(--text-muted)]"
                )}
              >
                <Calendar className="h-3.5 w-3.5" />
                Due {formatShortDate(tracker.due_date)}
                {tracker.is_overdue ? " (Overdue)" : ""}
              </span>
            ) : null}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button onClick={() => setLogOpen(true)}>
            <TrendingUp className="h-4 w-4" />
            <span>Log progress</span>
          </Button>
          <Button variant="outline" size="icon" onClick={() => setEditOpen(true)} aria-label="Edit tracker">
            <Pencil className="h-4 w-4" />
          </Button>
          <Button
            variant="outline"
            size="icon"
            onClick={() => archiveMut.mutate()}
            aria-label={tracker.is_archived ? "Restore tracker" : "Archive tracker"}
          >
            {tracker.is_archived ? (
              <ArchiveRestore className="h-4 w-4" />
            ) : (
              <Archive className="h-4 w-4" />
            )}
          </Button>
          <Button
            variant="destructiveOutline"
            size="icon"
            onClick={() => setDeleteOpen(true)}
            aria-label="Delete tracker"
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* Progress summary */}
      <Panel className="p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2">
          <div>
            <p className="text-xs font-medium text-[var(--text-muted)]">Current progress</p>
            <p className="mt-1 font-mono text-2xl font-semibold tabular-nums text-[var(--text)]">
              {formatMetricValue(
                tracker.current_value,
                tracker.target_value,
                tracker.metric_unit,
                tracker.custom_unit_label
              )}
            </p>
          </div>
          <span className="font-mono text-3xl font-semibold tabular-nums text-[var(--accent)]">
            {tracker.progress_pct.toFixed(0)}%
          </span>
        </div>
        <ProgressBar
          value={tracker.progress_pct}
          className="h-2.5"
          tone={tracker.is_overdue ? "danger" : tracker.progress_pct >= 100 ? "success" : "accent"}
        />
        {tracker.description ? (
          <p className="text-sm leading-relaxed text-[var(--text-secondary)] pt-1">
            {tracker.description}
          </p>
        ) : null}
        {tracker.tags.length > 0 ? (
          <div className="flex flex-wrap gap-1.5 pt-1">
            {tracker.tags.map((tag) => (
              <Badge key={tag.id} variant="neutral" className="font-mono text-[11px]">
                #{tag.name}
              </Badge>
            ))}
          </div>
        ) : null}
      </Panel>

      {/* Chart + Period summaries */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel className="lg:col-span-7">
          <PanelHeader>
            <h2 className="text-sm font-semibold text-[var(--text)]">Progress trajectory</h2>
            <span className="text-xs text-[var(--text-muted)] tabular-nums">
              {history?.total || 0} entries
            </span>
          </PanelHeader>
          <div className="h-[240px] p-4">
            {chartData.length === 0 ? (
              <div className="flex h-full items-center justify-center text-xs text-[var(--text-muted)]">
                Log your first progress entry to plot history.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                  <defs>
                    <linearGradient id="detailGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="var(--accent)" stopOpacity={0.2} />
                      <stop offset="95%" stopColor="var(--accent)" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="date"
                    tick={{ fontSize: 11, fill: "var(--text-muted)" }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    domain={[0, 100]}
                    tick={{ fontSize: 11, fill: "var(--text-muted)" }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "var(--surface)",
                      border: "1px solid var(--border)",
                      borderRadius: "6px",
                      fontSize: "12px",
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="progress_pct"
                    name="Progress %"
                    stroke="var(--accent)"
                    strokeWidth={2}
                    fill="url(#detailGrad)"
                    isAnimationActive={false}
                  />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </Panel>

        <Panel className="lg:col-span-5">
          <PanelHeader>
            <h2 className="text-sm font-semibold text-[var(--text)]">Weekly & monthly summary</h2>
          </PanelHeader>
          <div className="p-4 space-y-4 text-xs">
            <div>
              <p className="mb-2 font-medium text-[var(--text-muted)] uppercase tracking-wider text-[10px]">
                Recent weeks
              </p>
              {!history?.weekly_summary.length ? (
                <p className="text-[var(--text-muted)]">No weekly entries yet.</p>
              ) : (
                <div className="space-y-1.5">
                  {history.weekly_summary.slice(-4).reverse().map((w) => (
                    <div
                      key={w.period}
                      className="flex items-center justify-between rounded-md border border-[var(--border)] px-3 py-1.5 font-mono tabular-nums"
                    >
                      <span className="text-[var(--text-secondary)]">{w.period}</span>
                      <span className="text-[var(--text-muted)]">{w.entries_count} logs</span>
                      <span className="text-[var(--text)]">
                        {w.total_delta >= 0 ? "+" : ""}
                        {w.total_delta} ({Math.round(w.ending_pct)}%)
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div>
              <p className="mb-2 font-medium text-[var(--text-muted)] uppercase tracking-wider text-[10px]">
                Recent months
              </p>
              {!history?.monthly_summary.length ? (
                <p className="text-[var(--text-muted)]">No monthly entries yet.</p>
              ) : (
                <div className="space-y-1.5">
                  {history.monthly_summary.slice(-4).reverse().map((m) => (
                    <div
                      key={m.period}
                      className="flex items-center justify-between rounded-md border border-[var(--border)] px-3 py-1.5 font-mono tabular-nums"
                    >
                      <span className="text-[var(--text-secondary)]">{m.period}</span>
                      <span className="text-[var(--text-muted)]">{m.entries_count} logs</span>
                      <span className="text-[var(--text)]">{Math.round(m.ending_pct)}%</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </Panel>
      </div>

      {/* Immutable history log */}
      <Panel>
        <PanelHeader>
          <h2 className="text-sm font-semibold text-[var(--text)]">Progress history</h2>
          <Button variant="outline" size="sm" onClick={() => setLogOpen(true)}>
            Add entry
          </Button>
        </PanelHeader>
        {!history?.items.length ? (
          <p className="px-5 py-8 text-center text-xs text-[var(--text-muted)]">
            No progress updates recorded yet.
          </p>
        ) : (
          <div className="divide-y divide-[var(--border)]">
            {history.items.map((entry) => (
              <div
                key={entry.id}
                className="flex flex-col gap-2 px-5 py-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="space-y-0.5 min-w-0">
                  <div className="flex items-center gap-2 text-xs font-mono tabular-nums">
                    <span className="font-semibold text-[var(--accent)]">
                      {entry.delta_value >= 0 ? "+" : ""}
                      {entry.delta_value}
                    </span>
                    <span className="text-[var(--text)]">
                      → {entry.recorded_value} ({Math.round(entry.progress_pct)}%)
                    </span>
                    <span className="text-[var(--text-muted)]">· {entry.entry_date}</span>
                  </div>
                  {entry.note ? (
                    <p className="text-xs text-[var(--text-secondary)]">{entry.note}</p>
                  ) : null}
                </div>
                <div className="flex items-center gap-3 shrink-0">
                  <span className="text-[11px] text-[var(--text-muted)] tabular-nums">
                    {formatDateTime(entry.logged_at, user?.profile.timezone)}
                  </span>
                  <Button
                    variant="ghost"
                    size="iconSm"
                    aria-label="Remove progress entry"
                    onClick={() => deleteEntryMut.mutate(entry.id)}
                    className="hover:text-[var(--destructive)]"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>

      <TrackerFormDialog open={editOpen} onOpenChange={setEditOpen} tracker={tracker} />
      <LogProgressDialog open={logOpen} onOpenChange={setLogOpen} tracker={tracker} />
      <ConfirmDialog
        open={deleteOpen}
        onOpenChange={setDeleteOpen}
        title="Delete tracker"
        description={`Delete "${tracker.title}" permanently from your active list?`}
        confirmLabel="Delete"
        destructive
        loading={deleteMut.isPending}
        onConfirm={() => deleteMut.mutate()}
      />
    </div>
  );
}
