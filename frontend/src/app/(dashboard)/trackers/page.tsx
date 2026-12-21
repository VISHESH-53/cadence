"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ArchiveRestore,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  ListChecks,
  Pencil,
  Plus,
  Search,
  Trash2,
  TrendingUp,
} from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import React, { Suspense, useEffect, useState } from "react";
import { toast } from "sonner";
import { ConfirmDialog, EmptyState, ErrorPanel, PageHeader } from "@/components/shared/states";
import { PriorityBadge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, SelectField } from "@/components/ui/input";
import { Panel, ProgressBar, Skeleton } from "@/components/ui/primitives";
import { LogProgressDialog } from "@/features/trackers/progress-dialog";
import { TrackerFormDialog } from "@/features/trackers/tracker-form-dialog";
import {
  cn,
  COLOR_DOT_CLASSES,
  formatMetricValue,
  formatShortDate,
} from "@/lib/utils";
import { categoriesApi, tagsApi, trackersApi } from "@/services/api";
import type { Tracker, TrackerPriority, TrackerQueryParams, TrackerStatus } from "@/types/api";

function TrackersPageInner() {
  const params = useSearchParams();
  const queryClient = useQueryClient();

  const [searchInput, setSearchInput] = useState(params.get("q") || "");
  const [query, setQuery] = useState<TrackerQueryParams>({
    page: 1,
    page_size: 15,
    q: params.get("q") || "",
    status: "",
    priority: "",
    category_id: "",
    tag_id: "",
    archived: false,
    overdue: false,
    sort_by: "created_at",
    sort_dir: "desc",
  });

  const [createOpen, setCreateOpen] = useState(false);
  const [editing, setEditing] = useState<Tracker | null>(null);
  const [logging, setLogging] = useState<Tracker | null>(null);
  const [deleting, setDeleting] = useState<Tracker | null>(null);

  useEffect(() => {
    const urlQ = params.get("q") || "";
    setSearchInput(urlQ);
    setQuery((prev) => ({ ...prev, q: urlQ, page: 1 }));
  }, [params]);

  useEffect(() => {
    const timer = setTimeout(() => {
      setQuery((prev) => (prev.q === searchInput ? prev : { ...prev, q: searchInput, page: 1 }));
    }, 250);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const { data: categories = [] } = useQuery({
    queryKey: ["categories"],
    queryFn: categoriesApi.list,
  });

  const { data: tags = [] } = useQuery({
    queryKey: ["tags"],
    queryFn: tagsApi.list,
  });

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["trackers", query],
    queryFn: () =>
      trackersApi.list({
        ...query,
        overdue: query.overdue ? true : undefined,
      }),
  });

  const invalidateAll = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["trackers"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
      queryClient.invalidateQueries({ queryKey: ["analytics"] }),
      queryClient.invalidateQueries({ queryKey: ["activity"] }),
    ]);

  const archiveMut = useMutation({
    mutationFn: (t: Tracker) =>
      t.is_archived ? trackersApi.restore(t.id) : trackersApi.archive(t.id),
    onSuccess: (_res, t) => {
      void invalidateAll();
      toast.success(t.is_archived ? "Tracker restored." : "Tracker archived.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Action failed."),
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => trackersApi.delete(id, false),
    onSuccess: () => {
      void invalidateAll();
      setDeleting(null);
      toast.success("Tracker deleted.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Delete failed."),
  });

  const toggleSort = (field: NonNullable<TrackerQueryParams["sort_by"]>) => {
    setQuery((prev) => ({
      ...prev,
      page: 1,
      sort_by: field,
      sort_dir: prev.sort_by === field && prev.sort_dir === "desc" ? "asc" : "desc",
    }));
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="My Trackers"
        description="Organize, filter, sort, and update every active or archived goal."
        actions={
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" />
            <span>New tracker</span>
          </Button>
        }
      />

      {/* Filter toolbar */}
      <Panel className="p-3">
        <div className="flex flex-col gap-2.5 lg:flex-row lg:items-center">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--text-muted)]" />
            <Input
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Filter by title or description..."
              className="pl-8 h-8 text-xs"
            />
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
            <SelectField
              aria-label="Filter by status"
              className="h-8 text-xs"
              value={query.status || ""}
              onChange={(e) =>
                setQuery((p) => ({ ...p, status: e.target.value as TrackerStatus | "", page: 1 }))
              }
            >
              <option value="">All statuses</option>
              <option value="not_started">Not started</option>
              <option value="in_progress">In progress</option>
              <option value="paused">Paused</option>
              <option value="completed">Completed</option>
            </SelectField>

            <SelectField
              aria-label="Filter by priority"
              className="h-8 text-xs"
              value={query.priority || ""}
              onChange={(e) =>
                setQuery((p) => ({ ...p, priority: e.target.value as TrackerPriority | "", page: 1 }))
              }
            >
              <option value="">All priorities</option>
              <option value="urgent">Urgent</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </SelectField>

            <SelectField
              aria-label="Filter by category"
              className="h-8 text-xs"
              value={query.category_id || ""}
              onChange={(e) => setQuery((p) => ({ ...p, category_id: e.target.value, page: 1 }))}
            >
              <option value="">All categories</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </SelectField>

            <SelectField
              aria-label="Filter by tag"
              className="h-8 text-xs"
              value={query.tag_id || ""}
              onChange={(e) => setQuery((p) => ({ ...p, tag_id: e.target.value, page: 1 }))}
            >
              <option value="">All tags</option>
              {tags.map((t) => (
                <option key={t.id} value={t.id}>
                  #{t.name}
                </option>
              ))}
            </SelectField>
          </div>
        </div>

        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] pt-2.5">
          <div className="flex items-center gap-1.5">
            {[
              { label: "Active", archived: false, overdue: false },
              { label: "Overdue", archived: false, overdue: true },
              { label: "Archived", archived: true, overdue: false },
            ].map((tab) => {
              const active = query.archived === tab.archived && Boolean(query.overdue) === tab.overdue;
              return (
                <button
                  key={tab.label}
                  type="button"
                  onClick={() =>
                    setQuery((p) => ({
                      ...p,
                      archived: tab.archived,
                      overdue: tab.overdue,
                      page: 1,
                    }))
                  }
                  className={cn(
                    "rounded-md px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer",
                    active
                      ? "bg-[var(--accent-soft)] text-[var(--accent-text)]"
                      : "text-[var(--text-muted)] hover:bg-[var(--surface-hover)] hover:text-[var(--text)]"
                  )}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
            <span>Sort:</span>
            <SelectField
              aria-label="Sort trackers"
              className="h-7 w-auto text-xs"
              value={`${query.sort_by}:${query.sort_dir}`}
              onChange={(e) => {
                const [sort_by, sort_dir] = e.target.value.split(":") as [
                  NonNullable<TrackerQueryParams["sort_by"]>,
                  "asc" | "desc"
                ];
                setQuery((p) => ({ ...p, sort_by, sort_dir, page: 1 }));
              }}
            >
              <option value="created_at:desc">Newest first</option>
              <option value="due_date:asc">Deadline soonest</option>
              <option value="priority:desc">Priority highest</option>
              <option value="progress_pct:desc">Progress highest</option>
              <option value="progress_pct:asc">Progress lowest</option>
              <option value="status:desc">Status</option>
              <option value="title:asc">Title A–Z</option>
            </SelectField>
          </div>
        </div>
      </Panel>

      {error ? (
        <ErrorPanel
          message={error instanceof Error ? error.message : "Failed to load trackers."}
          onRetry={() => refetch()}
        />
      ) : null}

      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-14 w-full" />
          ))}
        </div>
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          icon={ListChecks}
          title={query.archived ? "No archived trackers" : "No trackers match your view"}
          description={
            query.q || query.status || query.priority || query.category_id || query.tag_id
              ? "Try adjusting your filters or search terms."
              : "Create a tracker to begin logging structured progress."
          }
          action={
            !query.archived ? (
              <Button onClick={() => setCreateOpen(true)}>
                <Plus className="h-4 w-4" />
                <span>Create tracker</span>
              </Button>
            ) : undefined
          }
        />
      ) : (
        <Panel className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[780px] border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-[var(--border)] bg-[var(--surface-subtle)]/60 text-[11px] font-medium uppercase tracking-wider text-[var(--text-muted)]">
                  <th className="px-4 py-2.5">
                    <button
                      type="button"
                      onClick={() => toggleSort("title")}
                      className="inline-flex items-center gap-1 hover:text-[var(--text)] cursor-pointer"
                    >
                      Tracker <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="px-3 py-2.5">Category</th>
                  <th className="px-3 py-2.5">
                    <button
                      type="button"
                      onClick={() => toggleSort("status")}
                      className="inline-flex items-center gap-1 hover:text-[var(--text)] cursor-pointer"
                    >
                      Status <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="px-3 py-2.5">
                    <button
                      type="button"
                      onClick={() => toggleSort("priority")}
                      className="inline-flex items-center gap-1 hover:text-[var(--text)] cursor-pointer"
                    >
                      Priority <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="px-3 py-2.5 w-44">
                    <button
                      type="button"
                      onClick={() => toggleSort("progress_pct")}
                      className="inline-flex items-center gap-1 hover:text-[var(--text)] cursor-pointer"
                    >
                      Progress <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="px-3 py-2.5">
                    <button
                      type="button"
                      onClick={() => toggleSort("due_date")}
                      className="inline-flex items-center gap-1 hover:text-[var(--text)] cursor-pointer"
                    >
                      Deadline <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="px-4 py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {data.items.map((t) => (
                  <tr
                    key={t.id}
                    className="group hover:bg-[var(--surface-hover)]/50 transition-colors"
                  >
                    <td className="px-4 py-3">
                      <Link
                        href={`/trackers/${t.id}`}
                        className="font-medium text-[var(--text)] hover:text-[var(--accent)]"
                      >
                        {t.title}
                      </Link>
                      {t.tags.length > 0 ? (
                        <div className="mt-1 flex flex-wrap gap-1">
                          {t.tags.slice(0, 3).map((tag) => (
                            <span
                              key={tag.id}
                              className="text-[10px] text-[var(--text-muted)] font-mono"
                            >
                              #{tag.name}
                            </span>
                          ))}
                        </div>
                      ) : null}
                    </td>
                    <td className="px-3 py-3 text-xs text-[var(--text-secondary)]">
                      {t.category ? (
                        <span className="inline-flex items-center gap-1.5">
                          <span
                            className={cn(
                              "h-2 w-2 rounded-full",
                              COLOR_DOT_CLASSES[t.category.color] || COLOR_DOT_CLASSES.slate
                            )}
                          />
                          {t.category.name}
                        </span>
                      ) : (
                        <span className="text-[var(--text-muted)]">Uncategorized</span>
                      )}
                    </td>
                    <td className="px-3 py-3">
                      <StatusBadge status={t.status} />
                    </td>
                    <td className="px-3 py-3">
                      <PriorityBadge priority={t.priority} />
                    </td>
                    <td className="px-3 py-3">
                      <div className="space-y-1">
                        <div className="flex items-center justify-between text-[11px] font-mono tabular-nums">
                          <span className="text-[var(--text-secondary)]">
                            {formatMetricValue(
                              t.current_value,
                              t.target_value,
                              t.metric_unit,
                              t.custom_unit_label
                            )}
                          </span>
                          <span className="font-medium text-[var(--text)]">
                            {Math.round(t.progress_pct)}%
                          </span>
                        </div>
                        <ProgressBar
                          value={t.progress_pct}
                          tone={t.is_overdue ? "danger" : t.progress_pct >= 100 ? "success" : "accent"}
                        />
                      </div>
                    </td>
                    <td className="px-3 py-3 text-xs tabular-nums whitespace-nowrap">
                      <span
                        className={cn(
                          t.is_overdue ? "font-medium text-[var(--destructive)]" : "text-[var(--text-secondary)]"
                        )}
                      >
                        {formatShortDate(t.due_date)}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1">
                        <Button
                          variant="ghost"
                          size="iconSm"
                          title="Log progress"
                          aria-label={`Log progress for ${t.title}`}
                          onClick={() => setLogging(t)}
                        >
                          <TrendingUp className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="iconSm"
                          title="Edit tracker"
                          aria-label={`Edit ${t.title}`}
                          onClick={() => setEditing(t)}
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="iconSm"
                          title={t.is_archived ? "Restore" : "Archive"}
                          aria-label={t.is_archived ? `Restore ${t.title}` : `Archive ${t.title}`}
                          onClick={() => archiveMut.mutate(t)}
                        >
                          {t.is_archived ? (
                            <ArchiveRestore className="h-3.5 w-3.5" />
                          ) : (
                            <Archive className="h-3.5 w-3.5" />
                          )}
                        </Button>
                        <Button
                          variant="ghost"
                          size="iconSm"
                          title="Delete"
                          aria-label={`Delete ${t.title}`}
                          onClick={() => setDeleting(t)}
                          className="hover:text-[var(--destructive)]"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="flex items-center justify-between border-t border-[var(--border)] px-4 py-2.5 text-xs text-[var(--text-muted)]">
            <span className="tabular-nums">
              Showing {data.items.length} of {data.meta.total} trackers
            </span>
            <div className="flex items-center gap-1.5">
              <Button
                variant="outline"
                size="sm"
                className="h-7 px-2"
                disabled={data.meta.page <= 1}
                onClick={() => setQuery((p) => ({ ...p, page: (p.page || 1) - 1 }))}
              >
                <ChevronLeft className="h-3.5 w-3.5" />
              </Button>
              <span className="px-2 tabular-nums">
                Page {data.meta.page} of {Math.max(1, data.meta.total_pages)}
              </span>
              <Button
                variant="outline"
                size="sm"
                className="h-7 px-2"
                disabled={data.meta.page >= data.meta.total_pages}
                onClick={() => setQuery((p) => ({ ...p, page: (p.page || 1) + 1 }))}
              >
                <ChevronRight className="h-3.5 w-3.5" />
              </Button>
            </div>
          </div>
        </Panel>
      )}

      <TrackerFormDialog
        open={createOpen || Boolean(editing)}
        onOpenChange={(open) => {
          if (!open) {
            setCreateOpen(false);
            setEditing(null);
          }
        }}
        tracker={editing}
      />
      <LogProgressDialog
        open={Boolean(logging)}
        onOpenChange={(open) => !open && setLogging(null)}
        tracker={logging}
      />
      <ConfirmDialog
        open={Boolean(deleting)}
        onOpenChange={(open) => !open && setDeleting(null)}
        title="Delete tracker"
        description={`Delete "${deleting?.title}"? It will be removed from your active workspace and analytics.`}
        confirmLabel="Delete"
        destructive
        loading={deleteMut.isPending}
        onConfirm={() => deleting && deleteMut.mutate(deleting.id)}
      />
    </div>
  );
}

export default function TrackersPage() {
  return (
    <Suspense fallback={<Skeleton className="h-96 w-full" />}>
      <TrackersPageInner />
    </Suspense>
  );
}
