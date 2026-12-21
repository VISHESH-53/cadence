"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FolderKanban, Plus, Timer } from "lucide-react";
import Link from "next/link";
import React, { useState } from "react";
import { toast } from "sonner";
import { EmptyState, ErrorPanel, PageHeader } from "@/components/shared/states";
import { Badge, PriorityBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Input, Label, SelectField, Textarea } from "@/components/ui/input";
import { Panel, ProgressBar, Skeleton } from "@/components/ui/primitives";
import { cn, COLOR_DOT_CLASSES, formatShortDate } from "@/lib/utils";
import { projectsApi } from "@/services/productivity-api";
import type { ColorToken, TrackerPriority } from "@/types/api";

export default function ProjectsPage() {
  const queryClient = useQueryClient();
  const [showArchived, setShowArchived] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [name, setName] = useState("");
  const [desc, setDesc] = useState("");
  const [color, setColor] = useState<ColorToken>("blue");
  const [priority, setPriority] = useState<TrackerPriority>("medium");
  const [dueDate, setDueDate] = useState("");

  const { data: projects = [], isLoading, error, refetch } = useQuery({
    queryKey: ["projects", showArchived],
    queryFn: () => projectsApi.list(showArchived),
  });

  const createMut = useMutation({
    mutationFn: () =>
      projectsApi.create({
        name: name.trim(),
        description: desc || undefined,
        color,
        priority,
        due_date: dueDate ? `${dueDate}T23:59:59Z` : null,
      }),
    onSuccess: () => {
      setCreateOpen(false);
      setName("");
      setDesc("");
      setDueDate("");
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      toast.success("Project created.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not create project."),
  });

  return (
    <div className="space-y-5">
      <PageHeader
        title="Projects"
        description="Coordinate tasks, Kanban boards, milestones, notes, timelines, and focus hours."
        actions={
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => setShowArchived((v) => !v)}>
              {showArchived ? "Hide archived" : "Show archived"}
            </Button>
            <Button size="sm" onClick={() => setCreateOpen(true)}>
              <Plus className="h-3.5 w-3.5" />
              <span>New project</span>
            </Button>
          </div>
        }
      />

      {error ? (
        <ErrorPanel message={error instanceof Error ? error.message : "Failed to load projects."} onRetry={() => refetch()} />
      ) : null}

      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-44" />)}
        </div>
      ) : projects.length === 0 ? (
        <EmptyState
          icon={FolderKanban}
          title="No projects yet"
          description="Group related tasks and milestones into a project with its own Kanban board."
          action={<Button onClick={() => setCreateOpen(true)}>Create project</Button>}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {projects.map((p) => (
            <Link key={p.id} href={`/projects/${p.id}`} className="block group">
              <Panel className="h-full p-5 space-y-3.5 transition-colors group-hover:border-[var(--border-strong)]">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className={cn("h-2.5 w-2.5 rounded-full shrink-0", COLOR_DOT_CLASSES[p.color])} />
                    <h2 className="text-sm font-semibold text-[var(--text)] truncate">{p.name}</h2>
                  </div>
                  <PriorityBadge priority={p.priority} />
                </div>
                {p.description ? (
                  <p className="text-xs text-[var(--text-muted)] line-clamp-2">{p.description}</p>
                ) : null}
                <div className="space-y-1.5">
                  <div className="flex justify-between text-[11px] font-mono tabular-nums text-[var(--text-secondary)]">
                    <span>{p.completed_task_count}/{p.task_count} tasks · {p.completed_milestone_count}/{p.milestone_count} milestones</span>
                    <span>{p.completion_pct.toFixed(0)}%</span>
                  </div>
                  <ProgressBar value={p.completion_pct} />
                </div>
                <div className="flex items-center justify-between pt-1 text-[11px] text-[var(--text-muted)]">
                  <Badge variant="neutral" className="capitalize">{p.status.replace("_", " ")}</Badge>
                  <span className="inline-flex items-center gap-2 font-mono tabular-nums">
                    {p.focus_minutes_total > 0 ? (
                      <span className="inline-flex items-center gap-1">
                        <Timer className="h-3 w-3" /> {p.focus_minutes_total}m
                      </span>
                    ) : null}
                    {p.due_date ? formatShortDate(p.due_date) : ""}
                  </span>
                </div>
              </Panel>
            </Link>
          ))}
        </div>
      )}

      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent title="New project" className="max-w-md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!name.trim()) return;
              createMut.mutate();
            }}
            className="space-y-3.5"
          >
            <div className="space-y-1.5">
              <Label htmlFor="pr-name">Project name</Label>
              <Input id="pr-name" value={name} onChange={(e) => setName(e.target.value)} required placeholder="Q1 Mobile Launch" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="pr-desc">Description</Label>
              <Textarea id="pr-desc" value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Goals, scope, deliverables..." />
            </div>
            <div className="grid grid-cols-3 gap-2.5">
              <SelectField value={color} onChange={(e) => setColor(e.target.value as ColorToken)} className="text-xs">
                {(["blue", "emerald", "amber", "rose", "violet", "cyan", "slate"] as ColorToken[]).map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </SelectField>
              <SelectField value={priority} onChange={(e) => setPriority(e.target.value as TrackerPriority)} className="text-xs">
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </SelectField>
              <Input type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} className="text-xs" />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={createMut.isPending}>Create project</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
