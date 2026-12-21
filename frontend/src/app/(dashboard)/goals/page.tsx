"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Plus, Target, Trash2 } from "lucide-react";
import { useSearchParams } from "next/navigation";
import React, { Suspense, useEffect, useState } from "react";
import { toast } from "sonner";
import { EmptyState, ErrorPanel, PageHeader } from "@/components/shared/states";
import { Badge, PriorityBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Input, Label, SelectField, Textarea } from "@/components/ui/input";
import { Panel, ProgressBar, Skeleton } from "@/components/ui/primitives";
import { cn, formatShortDate } from "@/lib/utils";
import { categoriesApi } from "@/services/api";
import { goalsApi, habitsApi, tasksApi } from "@/services/productivity-api";
import type { TrackerPriority } from "@/types/api";
import type { Goal } from "@/types/productivity";

function GoalsPageInner() {
  const params = useSearchParams();
  const queryClient = useQueryClient();
  const [createOpen, setCreateOpen] = useState(params.get("new") === "1");
  const [progressGoal, setProgressGoal] = useState<Goal | null>(null);
  const [progValue, setProgValue] = useState("");
  const [progNote, setProgNote] = useState("");
  const [msInputs, setMsInputs] = useState<Record<string, string>>({});

  // Create form
  const [title, setTitle] = useState("");
  const [desc, setDesc] = useState("");
  const [priority, setPriority] = useState<TrackerPriority>("medium");
  const [categoryId, setCategoryId] = useState("");
  const [target, setTarget] = useState("100");
  const [unit, setUnit] = useState("%");
  const [dueDate, setDueDate] = useState("");
  const [taskIds, setTaskIds] = useState<string[]>([]);
  const [habitIds, setHabitIds] = useState<string[]>([]);

  useEffect(() => {
    if (params.get("new") === "1") setCreateOpen(true);
  }, [params]);

  const { data: goals = [], isLoading, error, refetch } = useQuery({
    queryKey: ["goals"],
    queryFn: goalsApi.list,
  });
  const { data: categories = [] } = useQuery({
    queryKey: ["categories"],
    queryFn: categoriesApi.list,
    enabled: createOpen,
  });
  const { data: tasksData } = useQuery({
    queryKey: ["tasks", "goal-link"],
    queryFn: () => tasksApi.list({ view: "active", page_size: 100 }),
    enabled: createOpen,
  });
  const { data: habits = [] } = useQuery({
    queryKey: ["habits"],
    queryFn: () => habitsApi.list(false),
    enabled: createOpen,
  });

  const invalidate = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["goals"] }),
      queryClient.invalidateQueries({ queryKey: ["my-day"] }),
      queryClient.invalidateQueries({ queryKey: ["calendar"] }),
      queryClient.invalidateQueries({ queryKey: ["analytics-extended"] }),
    ]);

  const createMut = useMutation({
    mutationFn: () =>
      goalsApi.create({
        title: title.trim(),
        description: desc || undefined,
        category_id: categoryId || null,
        priority,
        unit_label: unit.trim() || "%",
        target_value: Number(target) || 100,
        due_date: dueDate ? `${dueDate}T23:59:59Z` : null,
        task_ids: taskIds,
        habit_ids: habitIds,
      }),
    onSuccess: () => {
      setCreateOpen(false);
      setTitle("");
      setDesc("");
      setTaskIds([]);
      setHabitIds([]);
      void invalidate();
      toast.success("Goal created.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not create goal."),
  });

  const logMut = useMutation({
    mutationFn: () =>
      goalsApi.logProgress(progressGoal!.id, {
        mode: "increment",
        value: Number(progValue) || 0,
        note: progNote || undefined,
      }),
    onSuccess: () => {
      setProgressGoal(null);
      setProgValue("");
      setProgNote("");
      void invalidate();
      toast.success("Goal progress recorded.");
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => goalsApi.delete(id),
    onSuccess: () => {
      void invalidate();
      toast.success("Goal deleted.");
    },
  });

  return (
    <div className="space-y-5">
      <PageHeader
        title="Goals"
        description="Track long-range outcomes with milestones, progress history, and linked tasks & habits."
        actions={
          <Button size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="h-3.5 w-3.5" />
            <span>New goal</span>
          </Button>
        }
      />

      {error ? (
        <ErrorPanel message={error instanceof Error ? error.message : "Could not load goals."} onRetry={() => refetch()} />
      ) : null}

      {isLoading ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {Array.from({ length: 2 }).map((_, i) => <Skeleton key={i} className="h-56" />)}
        </div>
      ) : goals.length === 0 ? (
        <EmptyState
          icon={Target}
          title="No goals set yet"
          description="Create measurable goals with milestones and link the tasks and habits that drive them."
          action={<Button onClick={() => setCreateOpen(true)}>Create goal</Button>}
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {goals.map((g) => (
            <Panel key={g.id} className="p-5 space-y-4">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-base font-semibold text-[var(--text)]">{g.title}</h2>
                    <PriorityBadge priority={g.priority} />
                    {g.status === "completed" ? <Badge variant="emerald">Completed</Badge> : null}
                  </div>
                  {g.description ? <p className="mt-1 text-xs text-[var(--text-muted)]">{g.description}</p> : null}
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  <Button variant="outline" size="sm" className="h-7 text-xs" onClick={() => setProgressGoal(g)}>
                    Update
                  </Button>
                  <Button variant="ghost" size="iconSm" aria-label={`Delete ${g.title}`} onClick={() => deleteMut.mutate(g.id)}>
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </div>

              <div className="space-y-1.5">
                <div className="flex justify-between text-xs font-mono tabular-nums">
                  <span>
                    {g.current_value} / {g.target_value} {g.unit_label}
                  </span>
                  <span className="font-semibold text-[var(--accent)]">{g.progress_pct.toFixed(0)}%</span>
                </div>
                <ProgressBar value={g.progress_pct} tone={g.is_overdue ? "danger" : g.progress_pct >= 100 ? "success" : "accent"} />
                <div className="flex justify-between text-[11px] text-[var(--text-muted)]">
                  <span>{g.category_name || "General"}</span>
                  {g.due_date ? <span>Due {formatShortDate(g.due_date)}</span> : null}
                </div>
              </div>

              {/* Milestones */}
              <div className="space-y-2 border-t border-[var(--border)] pt-3">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Milestones ({g.milestones.filter((m) => m.is_completed).length}/{g.milestones.length})
                </p>
                {g.milestones.map((m) => (
                  <div key={m.id} className="flex items-center justify-between text-xs">
                    <button
                      type="button"
                      onClick={async () => {
                        await goalsApi.updateMilestone(g.id, m.id, { is_completed: !m.is_completed });
                        void invalidate();
                      }}
                      className="flex items-center gap-2 cursor-pointer"
                    >
                      <span className={cn("h-3.5 w-3.5 rounded border flex items-center justify-center", m.is_completed ? "bg-[var(--success)] border-[var(--success)] text-white" : "border-[var(--border-strong)]")}>
                        {m.is_completed ? <Check className="h-2.5 w-2.5" /> : null}
                      </span>
                      <span className={m.is_completed ? "line-through text-[var(--text-muted)]" : ""}>{m.title}</span>
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await goalsApi.deleteMilestone(g.id, m.id);
                        void invalidate();
                      }}
                      className="text-[var(--text-muted)] hover:text-[var(--destructive)] cursor-pointer"
                    >
                      ×
                    </button>
                  </div>
                ))}
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    const v = (msInputs[g.id] || "").trim();
                    if (!v) return;
                    await goalsApi.addMilestone(g.id, { title: v });
                    setMsInputs((p) => ({ ...p, [g.id]: "" }));
                    void invalidate();
                  }}
                  className="flex gap-1.5"
                >
                  <Input
                    value={msInputs[g.id] || ""}
                    onChange={(e) => setMsInputs((p) => ({ ...p, [g.id]: e.target.value }))}
                    placeholder="Add milestone..."
                    className="h-7 text-xs"
                  />
                  <Button type="submit" variant="outline" size="sm" className="h-7 px-2">Add</Button>
                </form>
              </div>

              {(g.linked_tasks.length > 0 || g.linked_habits.length > 0) ? (
                <div className="flex flex-wrap gap-1.5 border-t border-[var(--border)] pt-3">
                  {g.linked_tasks.map((t) => (
                    <Badge key={t.id} variant="blue">{t.title}</Badge>
                  ))}
                  {g.linked_habits.map((h) => (
                    <Badge key={h.id} variant="emerald">{h.name}</Badge>
                  ))}
                </div>
              ) : null}
            </Panel>
          ))}
        </div>
      )}

      {/* Create Goal Dialog */}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent title="New goal" className="max-w-lg">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!title.trim()) return;
              createMut.mutate();
            }}
            className="space-y-3.5"
          >
            <div className="space-y-1.5">
              <Label htmlFor="gl-title">Goal title</Label>
              <Input id="gl-title" value={title} onChange={(e) => setTitle(e.target.value)} required placeholder="Launch SaaS to 100 active users" />
            </div>
            <Textarea value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Why this matters..." className="min-h-[68px]" />
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
              <Input type="number" min="1" value={target} onChange={(e) => setTarget(e.target.value)} placeholder="Target" className="text-xs" />
              <Input value={unit} onChange={(e) => setUnit(e.target.value)} placeholder="Unit" className="text-xs" />
              <SelectField value={priority} onChange={(e) => setPriority(e.target.value as TrackerPriority)} className="text-xs">
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </SelectField>
              <Input type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} className="text-xs" />
            </div>
            <SelectField value={categoryId} onChange={(e) => setCategoryId(e.target.value)} className="text-xs">
              <option value="">No category</option>
              {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </SelectField>
            {(tasksData?.items || []).length > 0 ? (
              <div className="space-y-1">
                <Label>Link tasks</Label>
                <div className="flex flex-wrap gap-1.5 max-h-24 overflow-y-auto">
                  {(tasksData?.items || []).slice(0, 12).map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => setTaskIds((p) => p.includes(t.id) ? p.filter((x) => x !== t.id) : [...p, t.id])}
                      className={cn("rounded border px-2 py-0.5 text-[11px] cursor-pointer", taskIds.includes(t.id) ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent-text)]" : "border-[var(--border)]")}
                    >
                      {t.title}
                    </button>
                  ))}
                </div>
              </div>
            ) : null}
            {habits.length > 0 ? (
              <div className="space-y-1">
                <Label>Link habits</Label>
                <div className="flex flex-wrap gap-1.5">
                  {habits.map((h) => (
                    <button
                      key={h.id}
                      type="button"
                      onClick={() => setHabitIds((p) => p.includes(h.id) ? p.filter((x) => x !== h.id) : [...p, h.id])}
                      className={cn("rounded border px-2 py-0.5 text-[11px] cursor-pointer", habitIds.includes(h.id) ? "border-emerald-600 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300" : "border-[var(--border)]")}
                    >
                      {h.name}
                    </button>
                  ))}
                </div>
              </div>
            ) : null}
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={createMut.isPending}>Create goal</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Progress dialog */}
      <Dialog open={Boolean(progressGoal)} onOpenChange={(o) => !o && setProgressGoal(null)}>
        <DialogContent title="Log goal progress" description={progressGoal?.title}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              logMut.mutate();
            }}
            className="space-y-3"
          >
            <Input type="number" step="any" placeholder="Amount to add" value={progValue} onChange={(e) => setProgValue(e.target.value)} required />
            <Textarea placeholder="Progress note..." value={progNote} onChange={(e) => setProgNote(e.target.value)} />
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setProgressGoal(null)}>Cancel</Button>
              <Button type="submit" disabled={logMut.isPending}>Save</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default function GoalsPage() {
  return (
    <Suspense fallback={<Skeleton className="h-96 w-full" />}>
      <GoalsPageInner />
    </Suspense>
  );
}
