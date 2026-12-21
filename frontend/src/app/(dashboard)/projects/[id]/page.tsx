"use client";

import * as Tabs from "@radix-ui/react-tabs";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ArrowLeft,
  Check,
  Plus,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import React, { useState } from "react";
import { toast } from "sonner";
import { ErrorPanel } from "@/components/shared/states";
import { Badge, PriorityBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Panel, PanelHeader, ProgressBar, Skeleton } from "@/components/ui/primitives";
import { QuickAddTaskDialog } from "@/features/tasks/quick-add-dialog";
import { cn, COLOR_DOT_CLASSES, formatShortDate } from "@/lib/utils";
import { projectsApi, tasksApi } from "@/services/productivity-api";
import type { Task, TaskStatus } from "@/types/productivity";

const KANBAN_COLS: { key: TaskStatus; label: string }[] = [
  { key: "todo", label: "To do" },
  { key: "in_progress", label: "In progress" },
  { key: "blocked", label: "Blocked" },
  { key: "done", label: "Done" },
];

export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();

  const [quickOpen, setQuickOpen] = useState(false);
  const [draggingTask, setDraggingTask] = useState<Task | null>(null);
  const [msTitle, setMsTitle] = useState("");
  const [msDue, setMsDue] = useState("");

  const { data: project, isLoading, error, refetch } = useQuery({
    queryKey: ["project", id],
    queryFn: () => projectsApi.get(id),
    enabled: Boolean(id),
  });

  const { data: tasksData } = useQuery({
    queryKey: ["tasks", "project", id],
    queryFn: () => tasksApi.list({ project_id: id, page_size: 200 }),
    enabled: Boolean(id),
  });

  const invalidate = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["project", id] }),
      queryClient.invalidateQueries({ queryKey: ["projects"] }),
      queryClient.invalidateQueries({ queryKey: ["tasks"] }),
    ]);

  const moveTaskMut = useMutation({
    mutationFn: ({ taskId, status }: { taskId: string; status: TaskStatus }) =>
      tasksApi.update(taskId, { status }),
    onSuccess: () => void invalidate(),
  });

  const archiveMut = useMutation({
    mutationFn: () =>
      projectsApi.update(id, { is_archived: !project?.is_archived }),
    onSuccess: () => {
      void invalidate();
      toast.success(project?.is_archived ? "Project restored." : "Project archived.");
    },
  });

  const deleteMut = useMutation({
    mutationFn: () => projectsApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      toast.success("Project deleted.");
      router.replace("/projects");
    },
  });

  if (isLoading) return <Skeleton className="h-96 w-full" />;
  if (error || !project) {
    return (
      <div className="space-y-4">
        <Link href="/projects" className="inline-flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to projects
        </Link>
        <ErrorPanel message={error instanceof Error ? error.message : "Project not found."} onRetry={() => refetch()} />
      </div>
    );
  }

  const tasks = tasksData?.items || [];

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
        <div className="space-y-1.5">
          <Link href="/projects" className="inline-flex items-center gap-1.5 text-xs text-[var(--text-muted)] hover:text-[var(--text)]">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to projects
          </Link>
          <div className="flex items-center gap-2.5">
            <span className={cn("h-3 w-3 rounded-full", COLOR_DOT_CLASSES[project.color])} />
            <h1 className="text-xl font-semibold tracking-tight">{project.name}</h1>
            <PriorityBadge priority={project.priority} />
          </div>
          {project.description ? <p className="text-sm text-[var(--text-muted)]">{project.description}</p> : null}
        </div>
        <div className="flex items-center gap-2">
          <Button size="sm" onClick={() => setQuickOpen(true)}>
            <Plus className="h-3.5 w-3.5" /> Add task
          </Button>
          <Button variant="outline" size="iconSm" aria-label="Archive project" onClick={() => archiveMut.mutate()}>
            <Archive className="h-3.5 w-3.5" />
          </Button>
          <Button variant="destructiveOutline" size="iconSm" aria-label="Delete project" onClick={() => deleteMut.mutate()}>
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      <Panel className="p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1 flex-1 min-w-[200px]">
          <div className="flex justify-between text-xs font-mono tabular-nums">
            <span>{project.completed_task_count}/{project.task_count} tasks · {project.completed_milestone_count}/{project.milestone_count} milestones</span>
            <span className="font-semibold text-[var(--accent)]">{project.completion_pct.toFixed(0)}%</span>
          </div>
          <ProgressBar value={project.completion_pct} className="h-2" />
        </div>
        <div className="text-xs font-mono text-[var(--text-muted)] tabular-nums">
          Focus logged: <strong className="text-[var(--text)]">{project.focus_minutes_total}m</strong>
          {project.due_date ? ` · Due ${formatShortDate(project.due_date)}` : ""}
        </div>
      </Panel>

      <Tabs.Root defaultValue="kanban" className="space-y-4">
        <Tabs.List className="flex flex-wrap gap-1 border-b border-[var(--border)]">
          {[
            { value: "kanban", label: "Kanban board" },
            { value: "list", label: "Task list" },
            { value: "milestones", label: "Milestones" },
            { value: "notes", label: "Notes" },
          ].map((t) => (
            <Tabs.Trigger
              key={t.value}
              value={t.value}
              className="border-b-2 border-transparent px-3 py-2 text-xs font-medium text-[var(--text-muted)] data-[state=active]:border-[var(--accent)] data-[state=active]:text-[var(--text)] cursor-pointer"
            >
              {t.label}
            </Tabs.Trigger>
          ))}
        </Tabs.List>

        <Tabs.Content value="kanban">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
            {KANBAN_COLS.map((col) => {
              const colTasks = tasks.filter((t) =>
                col.key === "todo" ? t.status === "todo" || t.status === "inbox" : t.status === col.key
              );
              return (
                <div
                  key={col.key}
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={() => {
                    if (draggingTask && draggingTask.status !== col.key) {
                      moveTaskMut.mutate({ taskId: draggingTask.id, status: col.key });
                    }
                    setDraggingTask(null);
                  }}
                  className="rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)]/40 p-2.5 space-y-2 min-h-[260px]"
                >
                  <div className="flex items-center justify-between px-1 text-xs font-semibold text-[var(--text-secondary)]">
                    <span>{col.label}</span>
                    <span className="font-mono text-[11px] text-[var(--text-muted)]">{colTasks.length}</span>
                  </div>
                  <div className="space-y-2">
                    {colTasks.map((t) => (
                      <div
                        key={t.id}
                        draggable
                        onDragStart={() => setDraggingTask(t)}
                        onDragEnd={() => setDraggingTask(null)}
                        className="rounded-md border border-[var(--border)] bg-[var(--surface)] p-2.5 space-y-1.5 cursor-grab active:cursor-grabbing hover:border-[var(--border-strong)]"
                      >
                        <p className="text-xs font-medium text-[var(--text)]">{t.title}</p>
                        <div className="flex items-center justify-between text-[10px]">
                          <PriorityBadge priority={t.priority} />
                          {t.due_at ? (
                            <span className="font-mono text-[var(--text-muted)]">{formatShortDate(t.due_at)}</span>
                          ) : null}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </Tabs.Content>

        <Tabs.Content value="list">
          <Panel className="divide-y divide-[var(--border)]">
            {tasks.length === 0 ? (
              <p className="p-8 text-center text-xs text-[var(--text-muted)]">No tasks linked yet.</p>
            ) : (
              tasks.map((t) => (
                <div key={t.id} className="flex items-center justify-between px-4 py-2.5 text-xs">
                  <button
                    type="button"
                    onClick={() => moveTaskMut.mutate({ taskId: t.id, status: t.status === "done" ? "todo" : "done" })}
                    className="flex items-center gap-2.5 cursor-pointer"
                  >
                    <span className={cn("h-4 w-4 rounded border flex items-center justify-center", t.status === "done" ? "bg-[var(--success)] border-[var(--success)] text-white" : "border-[var(--border-strong)]")}>
                      {t.status === "done" ? <Check className="h-3 w-3" /> : null}
                    </span>
                    <span className={cn("font-medium", t.status === "done" ? "line-through text-[var(--text-muted)]" : "")}>
                      {t.title}
                    </span>
                  </button>
                  <div className="flex items-center gap-2">
                    <Badge variant="neutral" className="capitalize">{t.status.replace("_", " ")}</Badge>
                    <PriorityBadge priority={t.priority} />
                  </div>
                </div>
              ))
            )}
          </Panel>
        </Tabs.Content>

        <Tabs.Content value="milestones" className="space-y-4">
          <Panel>
            <PanelHeader>
              <h2 className="text-sm font-semibold">Project milestones</h2>
            </PanelHeader>
            <div className="p-4 space-y-3">
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!msTitle.trim()) return;
                  await projectsApi.addMilestone(project.id, {
                    title: msTitle.trim(),
                    due_date: msDue ? `${msDue}T23:59:59Z` : null,
                  });
                  setMsTitle("");
                  setMsDue("");
                  void invalidate();
                  toast.success("Milestone added.");
                }}
                className="flex flex-col sm:flex-row gap-2"
              >
                <Input value={msTitle} onChange={(e) => setMsTitle(e.target.value)} placeholder="Milestone title..." className="h-8 text-xs flex-1" />
                <Input type="date" value={msDue} onChange={(e) => setMsDue(e.target.value)} className="h-8 sm:w-40 text-xs" />
                <Button type="submit" size="sm" className="h-8">Add</Button>
              </form>
              <div className="divide-y divide-[var(--border)]">
                {project.milestones.map((m) => (
                  <div key={m.id} className="flex items-center justify-between py-2.5 text-xs">
                    <button
                      type="button"
                      onClick={async () => {
                        await projectsApi.updateMilestone(project.id, m.id, { is_completed: !m.is_completed });
                        void invalidate();
                      }}
                      className="flex items-center gap-2.5 cursor-pointer"
                    >
                      <span className={cn("h-4 w-4 rounded border flex items-center justify-center", m.is_completed ? "bg-[var(--success)] border-[var(--success)] text-white" : "border-[var(--border-strong)]")}>
                        {m.is_completed ? <Check className="h-3 w-3" /> : null}
                      </span>
                      <span className={cn("font-medium", m.is_completed ? "line-through text-[var(--text-muted)]" : "")}>{m.title}</span>
                    </button>
                    <div className="flex items-center gap-2">
                      {m.due_date ? <span className="font-mono text-[11px] text-[var(--text-muted)]">{formatShortDate(m.due_date)}</span> : null}
                      <button
                        type="button"
                        onClick={async () => {
                          await projectsApi.deleteMilestone(project.id, m.id);
                          void invalidate();
                        }}
                        className="text-[var(--text-muted)] hover:text-[var(--destructive)] cursor-pointer"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </Panel>
        </Tabs.Content>

        <Tabs.Content value="notes">
          <Panel className="p-4 space-y-2">
            <Textarea
              key={project.id}
              defaultValue={project.notes || ""}
              onBlur={async (e) => {
                await projectsApi.update(project.id, { notes: e.target.value });
                toast.success("Project notes saved.");
              }}
              placeholder="Write project architecture notes, decisions, links..."
              className="min-h-[220px] text-sm"
            />
          </Panel>
        </Tabs.Content>
      </Tabs.Root>

      <QuickAddTaskDialog open={quickOpen} onOpenChange={setQuickOpen} defaultStatus="todo" defaultProjectId={project.id} />
    </div>
  );
}
