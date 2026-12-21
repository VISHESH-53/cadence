"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bookmark,
  Check,
  Copy,
  FileText,
  Lock,
  Plus,
  Repeat,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { useSearchParams } from "next/navigation";
import React, { Suspense, useEffect, useState } from "react";
import { toast } from "sonner";
import { EmptyState, ErrorPanel, PageHeader } from "@/components/shared/states";
import { Badge, PriorityBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Input, Label, SelectField, Textarea } from "@/components/ui/input";
import { Panel, Skeleton } from "@/components/ui/primitives";
import { QuickAddTaskDialog } from "@/features/tasks/quick-add-dialog";
import { cn, COLOR_DOT_CLASSES, formatShortDate } from "@/lib/utils";
import { projectsApi, tasksApi } from "@/services/productivity-api";
import type { TrackerPriority } from "@/types/api";
import type { Task, TaskStatus } from "@/types/productivity";

type ViewKey = "inbox" | "today" | "upcoming" | "all" | "completed" | "overdue" | "priority" | "project";

const VIEW_TABS: { key: ViewKey; label: string }[] = [
  { key: "inbox", label: "Inbox" },
  { key: "today", label: "Today" },
  { key: "upcoming", label: "Upcoming" },
  { key: "all", label: "All" },
  { key: "completed", label: "Completed" },
  { key: "overdue", label: "Overdue" },
  { key: "priority", label: "By Priority" },
  { key: "project", label: "By Project" },
];

function TasksPageInner() {
  const params = useSearchParams();
  const queryClient = useQueryClient();

  const [view, setView] = useState<ViewKey>("all");
  const [search, setSearch] = useState("");
  const [priorityFilter, setPriorityFilter] = useState<"" | TrackerPriority>("");
  const [projectFilter, setProjectFilter] = useState("");
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [activeTaskId, setActiveTaskId] = useState<string | null>(params.get("task"));
  const [quickOpen, setQuickOpen] = useState(false);
  const [templatesOpen, setTemplatesOpen] = useState(false);

  // Detail sub-forms
  const [subTitle, setSubTitle] = useState("");
  const [commentBody, setCommentBody] = useState("");
  const [depPick, setDepPick] = useState("");
  const [tplName, setTplName] = useState("");
  const [tplTitle, setTplTitle] = useState("");
  const [tplSubs, setTplSubs] = useState("");
  const [filterName, setFilterName] = useState("");

  useEffect(() => {
    const t = params.get("task");
    if (t) setActiveTaskId(t);
  }, [params]);

  const apiView =
    view === "priority" || view === "project" ? "active" : view;

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["tasks", apiView, search, priorityFilter, projectFilter],
    queryFn: () =>
      tasksApi.list({
        view: apiView,
        page_size: 100,
        q: search || undefined,
        priority: priorityFilter || undefined,
        project_id: projectFilter || undefined,
        sort_by: view === "priority" ? "priority" : "sort_order",
        sort_dir: view === "priority" ? "desc" : "asc",
      }),
  });

  const { data: activeTask } = useQuery({
    queryKey: ["task", activeTaskId],
    queryFn: () => tasksApi.get(activeTaskId!),
    enabled: Boolean(activeTaskId),
  });

  const { data: projects = [] } = useQuery({
    queryKey: ["projects"],
    queryFn: () => projectsApi.list(false),
  });
  const { data: templates = [] } = useQuery({
    queryKey: ["task-templates"],
    queryFn: tasksApi.templates,
    enabled: templatesOpen,
  });
  const { data: savedFilters = [] } = useQuery({
    queryKey: ["saved-filters"],
    queryFn: tasksApi.savedFilters,
  });

  const invalidate = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["tasks"] }),
      queryClient.invalidateQueries({ queryKey: ["task"] }),
      queryClient.invalidateQueries({ queryKey: ["my-day"] }),
      queryClient.invalidateQueries({ queryKey: ["calendar"] }),
      queryClient.invalidateQueries({ queryKey: ["projects"] }),
    ]);

  const updateMut = useMutation({
    mutationFn: ({ id, body }: { id: string; body: Parameters<typeof tasksApi.update>[1] }) =>
      tasksApi.update(id, body),
    onSuccess: () => void invalidate(),
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => tasksApi.delete(id),
    onSuccess: () => {
      setActiveTaskId(null);
      void invalidate();
      toast.success("Task deleted.");
    },
  });

  const dupMut = useMutation({
    mutationFn: (id: string) => tasksApi.duplicate(id),
    onSuccess: (t) => {
      void invalidate();
      setActiveTaskId(t.id);
      toast.success("Task duplicated.");
    },
  });

  const bulkStatusMut = useMutation({
    mutationFn: (status: TaskStatus) => tasksApi.bulkUpdate({ task_ids: selectedIds, status }),
    onSuccess: (res) => {
      setSelectedIds([]);
      void invalidate();
      toast.success(res.message);
    },
  });

  const bulkDeleteMut = useMutation({
    mutationFn: () => tasksApi.bulkDelete(selectedIds),
    onSuccess: (res) => {
      setSelectedIds([]);
      void invalidate();
      toast.success(res.message);
    },
  });

  const tasks = data?.items || [];

  const toggleSelected = (id: string) =>
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));

  const renderRow = (t: Task) => (
    <div
      key={t.id}
      className={cn(
        "flex items-center gap-3 px-4 py-2.5 text-xs hover:bg-[var(--surface-hover)]/50 transition-colors",
        activeTaskId === t.id ? "bg-[var(--accent-soft)]/40" : ""
      )}
    >
      <input
        type="checkbox"
        aria-label={`Select ${t.title}`}
        checked={selectedIds.includes(t.id)}
        onChange={() => toggleSelected(t.id)}
        className="h-3.5 w-3.5 accent-[var(--accent)] cursor-pointer"
      />
      <button
        type="button"
        aria-label={`Toggle ${t.title} complete`}
        onClick={() => {
          const prevStatus = t.status;
          const nextStatus = prevStatus === "done" ? "todo" : "done";
          updateMut.mutate(
            { id: t.id, body: { status: nextStatus } },
            {
              onSuccess: () =>
                toast.success(nextStatus === "done" ? `Completed "${t.title}".` : `Reopened "${t.title}".`, {
                  action: {
                    label: "Undo",
                    onClick: () => updateMut.mutate({ id: t.id, body: { status: prevStatus } }),
                  },
                }),
              onError: (err) => toast.error(err instanceof Error ? err.message : "Could not update task status."),
            }
          );
        }}
        className={cn(
          "flex h-4 w-4 shrink-0 items-center justify-center rounded border cursor-pointer",
          t.status === "done" ? "border-[var(--success)] bg-[var(--success)] text-white" : "border-[var(--border-strong)]"
        )}
      >
        {t.status === "done" ? <Check className="h-3 w-3" /> : null}
      </button>
      <button
        type="button"
        onClick={() => setActiveTaskId(t.id)}
        className="flex-1 min-w-0 text-left cursor-pointer"
      >
        <p className={cn("text-sm font-medium truncate", t.status === "done" ? "line-through text-[var(--text-muted)]" : "text-[var(--text)]")}>
          {t.title}
        </p>
        <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-[var(--text-muted)]">
          {t.project_name ? (
            <span className="inline-flex items-center gap-1">
              <span className={cn("h-1.5 w-1.5 rounded-full", COLOR_DOT_CLASSES[t.project_color || "blue"])} />
              {t.project_name}
            </span>
          ) : null}
          {t.subtask_count > 0 ? (
            <span className="font-mono tabular-nums">
              {t.completed_subtask_count}/{t.subtask_count} subtasks
            </span>
          ) : null}
          {t.blocked_by_count > 0 ? (
            <span className="inline-flex items-center gap-1 text-amber-600 dark:text-amber-400">
              <Lock className="h-3 w-3" />
              Blocked ({t.blocked_by_count})
            </span>
          ) : null}
          {t.is_recurring ? (
            <span className="inline-flex items-center gap-1 text-[var(--accent)]">
              <Repeat className="h-3 w-3" />
              {t.recurrence_frequency}
            </span>
          ) : null}
          {t.estimated_minutes ? (
            <span className="font-mono tabular-nums">
              {t.actual_minutes}m / {t.estimated_minutes}m
            </span>
          ) : null}
        </div>
      </button>
      <div className="hidden sm:flex items-center gap-2 shrink-0">
        <PriorityBadge priority={t.priority} />
        {t.due_at ? (
          <span className={cn("font-mono text-[11px] tabular-nums", t.is_overdue ? "text-[var(--destructive)] font-medium" : "text-[var(--text-muted)]")}>
            {formatShortDate(t.due_at)}
          </span>
        ) : null}
      </div>
    </div>
  );

  const groupedByPriority = (["urgent", "high", "medium", "low"] as TrackerPriority[]).map((p) => ({
    label: p.toUpperCase(),
    items: tasks.filter((t) => t.priority === p),
  }));

  const groupedByProject = [
    ...projects.map((p) => ({ label: p.name, items: tasks.filter((t) => t.project_id === p.id) })),
    { label: "No project", items: tasks.filter((t) => !t.project_id) },
  ].filter((g) => g.items.length > 0);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Tasks"
        description="Inbox, subtasks, dependencies, recurring schedules, templates, bulk actions, and saved views."
        actions={
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => setTemplatesOpen(true)}>
              <FileText className="h-3.5 w-3.5" />
              <span>Templates</span>
            </Button>
            <Button size="sm" onClick={() => setQuickOpen(true)}>
              <Plus className="h-3.5 w-3.5" />
              <span>New task</span>
            </Button>
          </div>
        }
      />

      {/* View tabs */}
      <div className="flex flex-wrap gap-1 border-b border-[var(--border)]">
        {VIEW_TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => {
              setView(t.key);
              setSelectedIds([]);
            }}
            className={cn(
              "border-b-2 px-3 py-2 text-xs font-medium transition-colors cursor-pointer",
              view === t.key
                ? "border-[var(--accent)] text-[var(--text)]"
                : "border-transparent text-[var(--text-muted)] hover:text-[var(--text)]"
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Filters & saved filters */}
      <Panel className="p-3 space-y-2.5">
        <div className="flex flex-col sm:flex-row gap-2">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--text-muted)]" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search titles, descriptions, notes..."
              className="h-8 pl-8 text-xs"
            />
          </div>
          <SelectField value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value as "" | TrackerPriority)} className="h-8 sm:w-36 text-xs">
            <option value="">All priorities</option>
            <option value="urgent">Urgent</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </SelectField>
          <SelectField value={projectFilter} onChange={(e) => setProjectFilter(e.target.value)} className="h-8 sm:w-44 text-xs">
            <option value="">All projects</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </SelectField>
          <div className="flex gap-1">
            <Input
              value={filterName}
              onChange={(e) => setFilterName(e.target.value)}
              placeholder="Save filter as..."
              className="h-8 w-32 text-xs"
            />
            <Button
              variant="outline"
              size="sm"
              className="h-8 px-2"
              disabled={!filterName.trim()}
              onClick={async () => {
                await tasksApi.saveFilter(filterName.trim(), {
                  view,
                  q: search,
                  priority: priorityFilter,
                  project_id: projectFilter,
                });
                setFilterName("");
                queryClient.invalidateQueries({ queryKey: ["saved-filters"] });
                toast.success("Filter saved.");
              }}
              aria-label="Save filter"
            >
              <Bookmark className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>

        {savedFilters.length > 0 ? (
          <div className="flex flex-wrap items-center gap-1.5 border-t border-[var(--border)] pt-2 text-[11px]">
            <span className="text-[var(--text-muted)]">Saved:</span>
            {savedFilters.map((sf) => (
              <span key={sf.id} className="inline-flex items-center gap-1 rounded border border-[var(--border)] bg-[var(--surface-subtle)] px-2 py-0.5">
                <button
                  type="button"
                  onClick={() => {
                    const c = sf.criteria_json;
                    if (typeof c.view === "string") setView(c.view as ViewKey);
                    setSearch(String(c.q || ""));
                    setPriorityFilter((c.priority || "") as "" | TrackerPriority);
                    setProjectFilter(String(c.project_id || ""));
                  }}
                  className="hover:text-[var(--accent)] cursor-pointer"
                >
                  {sf.name}
                </button>
                <button
                  type="button"
                  aria-label={`Delete saved filter ${sf.name}`}
                  onClick={async () => {
                    await tasksApi.deleteFilter(sf.id);
                    queryClient.invalidateQueries({ queryKey: ["saved-filters"] });
                  }}
                  className="text-[var(--text-muted)] hover:text-[var(--destructive)] cursor-pointer"
                >
                  ×
                </button>
              </span>
            ))}
          </div>
        ) : null}

        {selectedIds.length > 0 ? (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-blue-200 dark:border-blue-900/60 bg-[var(--accent-soft)] px-3 py-1.5 text-xs">
            <span className="font-medium tabular-nums">{selectedIds.length} selected</span>
            <div className="flex items-center gap-1.5">
              <Button variant="outline" size="sm" className="h-7 text-[11px]" onClick={() => bulkStatusMut.mutate("done")}>
                Mark done
              </Button>
              <Button variant="outline" size="sm" className="h-7 text-[11px]" onClick={() => bulkStatusMut.mutate("todo")}>
                Move to To do
              </Button>
              <Button variant="destructive" size="sm" className="h-7 text-[11px]" onClick={() => bulkDeleteMut.mutate()}>
                Delete selected
              </Button>
            </div>
          </div>
        ) : null}
      </Panel>

      {error ? (
        <ErrorPanel message={error instanceof Error ? error.message : "Could not load tasks."} onRetry={() => refetch()} />
      ) : null}

      <div className="flex gap-4 items-start">
        <Panel className="flex-1 min-w-0 divide-y divide-[var(--border)] overflow-hidden">
          {isLoading ? (
            <div className="p-4 space-y-2">
              {Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-12 w-full" />)}
            </div>
          ) : tasks.length === 0 ? (
            <div className="p-6">
              <EmptyState
                icon={Check}
                title="No tasks here"
                description="Press N or click New task to capture work with natural dates."
                action={<Button size="sm" onClick={() => setQuickOpen(true)}>Add task</Button>}
              />
            </div>
          ) : view === "priority" ? (
            groupedByPriority
              .filter((g) => g.items.length > 0)
              .map((g) => (
                <div key={g.label}>
                  <p className="bg-[var(--surface-subtle)]/60 px-4 py-1.5 text-[10px] font-semibold tracking-wider text-[var(--text-muted)]">
                    {g.label} ({g.items.length})
                  </p>
                  <div className="divide-y divide-[var(--border)]">{g.items.map(renderRow)}</div>
                </div>
              ))
          ) : view === "project" ? (
            groupedByProject.map((g) => (
              <div key={g.label}>
                <p className="bg-[var(--surface-subtle)]/60 px-4 py-1.5 text-[10px] font-semibold tracking-wider text-[var(--text-muted)]">
                  {g.label} ({g.items.length})
                </p>
                <div className="divide-y divide-[var(--border)]">{g.items.map(renderRow)}</div>
              </div>
            ))
          ) : (
            tasks.map(renderRow)
          )}
        </Panel>

        {/* Task Detail Side Panel (sticky on desktop, slide-over drawer on mobile) */}
        {activeTask ? (
          <>
            <div
              className="fixed inset-0 z-40 bg-black/40 lg:hidden"
              onClick={() => setActiveTaskId(null)}
              aria-hidden="true"
            />
            <Panel className="fixed inset-x-3 bottom-16 z-50 max-h-[75vh] overflow-y-auto p-4 space-y-4 shadow-xl lg:sticky lg:inset-x-auto lg:bottom-auto lg:top-20 lg:z-auto lg:w-[360px] lg:shrink-0 lg:max-h-[82vh] lg:shadow-none">
            <div className="flex items-start justify-between gap-2">
              <Input
                defaultValue={activeTask.title}
                key={activeTask.id}
                onBlur={(e) => {
                  const val = e.target.value.trim();
                  if (val && val !== activeTask.title) updateMut.mutate({ id: activeTask.id, body: { title: val } });
                }}
                className="font-semibold border-transparent hover:border-[var(--border)] px-1 h-8"
              />
              <button
                type="button"
                aria-label="Close task details"
                onClick={() => setActiveTaskId(null)}
                className="p-1 text-[var(--text-muted)] hover:text-[var(--text)] cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-2 text-xs">
              <SelectField
                value={activeTask.status}
                onChange={(e) => updateMut.mutate({ id: activeTask.id, body: { status: e.target.value as TaskStatus } })}
                className="h-8 text-xs"
              >
                <option value="inbox">Inbox</option>
                <option value="todo">To do</option>
                <option value="in_progress">In progress</option>
                <option value="blocked">Blocked</option>
                <option value="done">Done</option>
              </SelectField>
              <SelectField
                value={activeTask.priority}
                onChange={(e) => updateMut.mutate({ id: activeTask.id, body: { priority: e.target.value as TrackerPriority } })}
                className="h-8 text-xs"
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </SelectField>
            </div>

            <div className="space-y-1">
              <Label>Notes</Label>
              <Textarea
                key={`notes-${activeTask.id}`}
                defaultValue={activeTask.notes || ""}
                onBlur={(e) => updateMut.mutate({ id: activeTask.id, body: { notes: e.target.value } })}
                placeholder="Context, links, specs..."
                className="min-h-[72px] text-xs"
              />
            </div>

            {/* Subtasks */}
            <div className="space-y-2 border-t border-[var(--border)] pt-3">
              <p className="text-xs font-semibold">
                Subtasks ({activeTask.completed_subtask_count}/{activeTask.subtask_count})
              </p>
              <div className="space-y-1">
                {activeTask.subtasks.map((s) => (
                  <div key={s.id} className="flex items-center justify-between gap-2 text-xs">
                    <button
                      type="button"
                      onClick={async () => {
                        await tasksApi.updateSubtask(activeTask.id, s.id, { is_completed: !s.is_completed });
                        void invalidate();
                      }}
                      className="flex items-center gap-2 min-w-0 cursor-pointer text-left"
                    >
                      <span className={cn("h-3.5 w-3.5 rounded border flex items-center justify-center shrink-0", s.is_completed ? "bg-[var(--success)] border-[var(--success)] text-white" : "border-[var(--border-strong)]")}>
                        {s.is_completed ? <Check className="h-2.5 w-2.5" /> : null}
                      </span>
                      <span className={cn("truncate", s.is_completed ? "line-through text-[var(--text-muted)]" : "")}>{s.title}</span>
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await tasksApi.deleteSubtask(activeTask.id, s.id);
                        void invalidate();
                      }}
                      className="text-[var(--text-muted)] hover:text-[var(--destructive)] cursor-pointer"
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!subTitle.trim()) return;
                  await tasksApi.addSubtask(activeTask.id, subTitle.trim());
                  setSubTitle("");
                  void invalidate();
                }}
                className="flex gap-1.5"
              >
                <Input value={subTitle} onChange={(e) => setSubTitle(e.target.value)} placeholder="Add subtask..." className="h-7 text-xs" />
                <Button type="submit" variant="outline" size="sm" className="h-7 px-2">Add</Button>
              </form>
            </div>

            {/* Dependencies */}
            <div className="space-y-2 border-t border-[var(--border)] pt-3">
              <p className="text-xs font-semibold">Dependencies</p>
              {activeTask.dependencies.map((d) => (
                <div key={d.id} className="flex items-center justify-between text-xs">
                  <span className="truncate">{d.title}</span>
                  <div className="flex items-center gap-1.5">
                    <Badge variant={d.status === "done" ? "emerald" : "amber"}>{d.status}</Badge>
                    <button
                      type="button"
                      onClick={async () => {
                        await tasksApi.removeDependency(activeTask.id, d.id);
                        void invalidate();
                      }}
                      className="text-[var(--text-muted)] hover:text-[var(--destructive)] cursor-pointer"
                    >
                      ×
                    </button>
                  </div>
                </div>
              ))}
              <div className="flex gap-1.5">
                <SelectField value={depPick} onChange={(e) => setDepPick(e.target.value)} className="h-7 text-xs">
                  <option value="">Depends on...</option>
                  {tasks
                    .filter((t) => t.id !== activeTask.id && !activeTask.dependencies.some((d) => d.id === t.id))
                    .map((t) => (
                      <option key={t.id} value={t.id}>{t.title}</option>
                    ))}
                </SelectField>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-7 px-2"
                  disabled={!depPick}
                  onClick={async () => {
                    try {
                      await tasksApi.addDependency(activeTask.id, depPick);
                      setDepPick("");
                      void invalidate();
                    } catch (err) {
                      toast.error(err instanceof Error ? err.message : "Could not add dependency.");
                    }
                  }}
                >
                  Link
                </Button>
              </div>
            </div>

            {/* Comments */}
            <div className="space-y-2 border-t border-[var(--border)] pt-3">
              <p className="text-xs font-semibold">Comments ({activeTask.comments.length})</p>
              <div className="space-y-2">
                {activeTask.comments.map((c) => (
                  <div key={c.id} className="rounded border border-[var(--border)] bg-[var(--surface-subtle)] p-2 text-xs">
                    <p className="text-[var(--text)]">{c.body}</p>
                    <div className="mt-1 flex justify-between text-[10px] text-[var(--text-muted)]">
                      <span>{formatShortDate(c.created_at)}</span>
                      <button
                        type="button"
                        onClick={async () => {
                          await tasksApi.deleteComment(activeTask.id, c.id);
                          void invalidate();
                        }}
                        className="hover:text-[var(--destructive)] cursor-pointer"
                      >
                        Delete
                      </button>
                    </div>
                  </div>
                ))}
              </div>
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!commentBody.trim()) return;
                  await tasksApi.addComment(activeTask.id, commentBody.trim());
                  setCommentBody("");
                  void invalidate();
                }}
                className="flex gap-1.5"
              >
                <Input value={commentBody} onChange={(e) => setCommentBody(e.target.value)} placeholder="Add comment..." className="h-7 text-xs" />
                <Button type="submit" variant="outline" size="sm" className="h-7 px-2">Post</Button>
              </form>
            </div>

            {/* Actions */}
            <div className="flex gap-2 border-t border-[var(--border)] pt-3">
              <Button variant="outline" size="sm" className="flex-1 text-xs" onClick={() => dupMut.mutate(activeTask.id)}>
                <Copy className="h-3 w-3" />
                Duplicate
              </Button>
              <Button variant="destructiveOutline" size="iconSm" aria-label="Delete task" onClick={() => deleteMut.mutate(activeTask.id)}>
                <Trash2 className="h-3.5 w-3.5" />
              </Button>
            </div>
          </Panel>
          </>
        ) : null}
      </div>

      <QuickAddTaskDialog open={quickOpen} onOpenChange={setQuickOpen} defaultStatus={view === "inbox" ? "inbox" : "todo"} />

      {/* Templates Modal */}
      <Dialog open={templatesOpen} onOpenChange={setTemplatesOpen}>
        <DialogContent title="Task templates" description="Create reusable checklists and spawn tasks in one click.">
          <div className="space-y-4">
            <div className="space-y-2">
              {templates.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">No templates saved yet.</p>
              ) : (
                templates.map((tpl) => (
                  <div key={tpl.id} className="flex items-center justify-between gap-2 rounded border border-[var(--border)] p-2.5 text-xs">
                    <div className="min-w-0">
                      <p className="font-medium truncate">{tpl.name}</p>
                      <p className="text-[11px] text-[var(--text-muted)] truncate">
                        {tpl.title_template} · {tpl.subtask_titles.length} subtasks
                      </p>
                    </div>
                    <div className="flex items-center gap-1">
                      <Button
                        size="sm"
                        className="h-7 text-[11px]"
                        onClick={async () => {
                          await tasksApi.instantiateTemplate(tpl.id);
                          void invalidate();
                          setTemplatesOpen(false);
                          toast.success(`Created task from "${tpl.name}".`);
                        }}
                      >
                        Use
                      </Button>
                      <Button
                        variant="ghost"
                        size="iconSm"
                        onClick={async () => {
                          await tasksApi.deleteTemplate(tpl.id);
                          queryClient.invalidateQueries({ queryKey: ["task-templates"] });
                        }}
                      >
                        <Trash2 className="h-3 w-3" />
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </div>

            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!tplName.trim() || !tplTitle.trim()) return;
                await tasksApi.createTemplate({
                  name: tplName.trim(),
                  title_template: tplTitle.trim(),
                  subtask_titles: tplSubs.split(",").map((s) => s.trim()).filter(Boolean),
                });
                setTplName("");
                setTplTitle("");
                setTplSubs("");
                queryClient.invalidateQueries({ queryKey: ["task-templates"] });
                toast.success("Template saved.");
              }}
              className="space-y-2.5 border-t border-[var(--border)] pt-3"
            >
              <Input value={tplName} onChange={(e) => setTplName(e.target.value)} placeholder="Template name (e.g. Weekly Review)" className="h-8 text-xs" />
              <Input value={tplTitle} onChange={(e) => setTplTitle(e.target.value)} placeholder="Task title" className="h-8 text-xs" />
              <Input value={tplSubs} onChange={(e) => setTplSubs(e.target.value)} placeholder="Subtasks (comma separated)" className="h-8 text-xs" />
              <Button type="submit" size="sm" className="w-full">Save template</Button>
            </form>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default function TasksPage() {
  return (
    <Suspense fallback={<Skeleton className="h-96 w-full" />}>
      <TasksPageInner />
    </Suspense>
  );
}
