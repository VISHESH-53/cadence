"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  CheckSquare,
  FolderKanban,
  ListChecks,
  Loader2,
  Repeat,
  Sparkles,
  Target,
  Wand2,
} from "lucide-react";
import Link from "next/link";
import React, { useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Panel, PanelHeader } from "@/components/ui/primitives";
import { VoiceInputButton } from "@/components/ui/voice-input";
import { AIStatusBanner } from "@/features/ai/ai-status-banner";
import { aiApi } from "@/services/ai-api";
import type { BootstrapApplyResponse, BootstrapBlueprint } from "@/types/ai-lifeos";

const EXAMPLES = [
  {
    label: "CS Student + DSA + Gym",
    text: "I'm a final-year CS student waking at 7am, college 09:00-16:00, commute 30 min, sleep at 11pm. I want to master DSA (150 problems in 3 months), build a SaaS Portfolio project, keep a daily Gym (60 min) and Reading (20 min) habit, track my GPA and ML coursework, and submit my ML assignment by Friday.",
  },
  {
    label: "Software Engineer + Side Project",
    text: "I'm a software engineer working 10:00-18:00, wake at 7:30am, sleep at 11:30pm, morning person. Build my Indie SaaS App project, launch MVP next month, track deep work hours, daily Workout (45 min) and Journaling habit, finish landing page copy tomorrow and prepare architecture doc by Friday.",
  },
  {
    label: "Exam Prep Sprint",
    text: "Preparing for university finals this month, wake at 6:30am, sleep at 11pm. Track 100 hours of study progress, daily Meditation and Evening Walk habit, complete DBMS revision project, finish Operating Systems notes tomorrow and submit practice mock test by Sunday.",
  },
];

export default function AISetupPage() {
  const queryClient = useQueryClient();
  const [prompt, setPrompt] = useState("");
  const [refineText, setRefineText] = useState("");
  const [blueprint, setBlueprint] = useState<BootstrapBlueprint | null>(null);
  const [aiMode, setAiMode] = useState<"hybrid_llm" | "deterministic" | null>(null);
  const [applied, setApplied] = useState<BootstrapApplyResponse | null>(null);

  const { data: status } = useQuery({ queryKey: ["ai-status"], queryFn: () => aiApi.status() });

  const previewMut = useMutation({
    mutationFn: () => aiApi.bootstrapPreview(prompt.trim()),
    onSuccess: (res) => {
      setBlueprint(res.blueprint);
      setAiMode(res.ai_mode);
      setApplied(null);
      toast.success("Workspace blueprint ready — review & click Create Everything.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not analyze prompt."),
  });

  const refineMut = useMutation({
    mutationFn: () => {
      if (!blueprint) throw new Error("No blueprint yet.");
      return aiApi.bootstrapRefine(blueprint, refineText.trim());
    },
    onSuccess: (res) => {
      setBlueprint(res.blueprint);
      setAiMode(res.ai_mode);
      setRefineText("");
      toast.success("Blueprint updated.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not refine blueprint."),
  });

  const applyMut = useMutation({
    mutationFn: (bp: BootstrapBlueprint) => aiApi.bootstrapApply(bp),
    onSuccess: async (res) => {
      setApplied(res);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
        queryClient.invalidateQueries({ queryKey: ["trackers"] }),
        queryClient.invalidateQueries({ queryKey: ["goals"] }),
        queryClient.invalidateQueries({ queryKey: ["habits"] }),
        queryClient.invalidateQueries({ queryKey: ["projects"] }),
        queryClient.invalidateQueries({ queryKey: ["tasks"] }),
        queryClient.invalidateQueries({ queryKey: ["my-day"] }),
        queryClient.invalidateQueries({ queryKey: ["calendar"] }),
        queryClient.invalidateQueries({ queryKey: ["ai-profile"] }),
        queryClient.invalidateQueries({ queryKey: ["ai-plan"] }),
        queryClient.invalidateQueries({ queryKey: ["ai-status"] }),
      ]);
      toast.success(res.message);
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not create workspace items."),
  });

  const selectedCount = blueprint
    ? blueprint.trackers.filter((i) => i.selected).length +
      blueprint.goals.filter((i) => i.selected).length +
      blueprint.habits.filter((i) => i.selected).length +
      blueprint.projects.filter((i) => i.selected).length +
      blueprint.tasks.filter((i) => i.selected).length
    : 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="1-Prompt Workspace Setup"
        description="Describe your routine, goals, projects, habits, trackers, and deadlines in one message — review the preview, then create everything in one click."
      />

      <AIStatusBanner status={status} />

      <Panel className="p-5 space-y-4">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <label htmlFor="bootstrap-prompt" className="text-xs font-semibold text-[var(--text)]">
              Tell Cadence about your life &amp; what you want to track
            </label>
            <div className="flex flex-wrap gap-1.5">
              {EXAMPLES.map((ex) => (
                <button
                  key={ex.label}
                  type="button"
                  onClick={() => setPrompt(ex.text)}
                  className="rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] px-2.5 py-1 text-[11px] text-[var(--text-secondary)] hover:text-[var(--text)] hover:border-[var(--border-strong)] cursor-pointer"
                >
                  {ex.label}
                </button>
              ))}
            </div>
          </div>
          <Textarea
            id="bootstrap-prompt"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Example: I'm a CS student waking at 7am, college 9am-4pm, commute 30 min. I want to master DSA (150 problems in 3 months), build a Portfolio SaaS project, daily gym 60 min & reading 20 min, track GPA, and submit my ML assignment by Friday..."
            className="min-h-[120px] text-xs leading-relaxed"
          />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="text-[11px] text-[var(--text-muted)]">
            Nothing is written to your database until you review the preview and click <strong>Create Everything</strong>. Duplicates are skipped automatically.
          </span>
          <div className="flex items-center gap-2">
            <VoiceInputButton onTranscript={(t) => setPrompt((p) => (p ? `${p} ${t}` : t))} />
            <Button
              onClick={() => previewMut.mutate()}
              disabled={prompt.trim().length < 5 || previewMut.isPending}
            >
              {previewMut.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Wand2 className="h-4 w-4" />}
              <span>Generate Preview</span>
            </Button>
          </div>
        </div>
      </Panel>

      {applied ? (
        <Panel className="p-5 space-y-4 border-emerald-200 dark:border-emerald-900/60 bg-emerald-50/40 dark:bg-emerald-950/20">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="h-5 w-5 text-[var(--success)] shrink-0 mt-0.5" />
            <div className="space-y-1">
              <p className="text-sm font-semibold text-[var(--text)]">Workspace created!</p>
              <p className="text-xs text-[var(--text-secondary)]">
                {applied.message}
                {applied.created.skipped_duplicates
                  ? ` (${applied.created.skipped_duplicates} duplicate item(s) skipped.)`
                  : ""}
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button asChild size="sm"><Link href="/ai-planner"><Sparkles className="h-3.5 w-3.5" /> Open AI Daily Planner</Link></Button>
            <Button asChild variant="outline" size="sm"><Link href="/dashboard">Overview</Link></Button>
            <Button asChild variant="outline" size="sm"><Link href="/trackers">Trackers ({applied.created.trackers})</Link></Button>
            <Button asChild variant="outline" size="sm"><Link href="/goals">Goals ({applied.created.goals})</Link></Button>
            <Button asChild variant="outline" size="sm"><Link href="/habits">Habits ({applied.created.habits})</Link></Button>
            <Button asChild variant="outline" size="sm"><Link href="/projects">Projects ({applied.created.projects})</Link></Button>
            <Button asChild variant="outline" size="sm"><Link href="/tasks">Tasks ({applied.created.tasks})</Link></Button>
          </div>
        </Panel>
      ) : null}

      {blueprint && !applied ? (
        <div className="space-y-5">
          <Panel className="p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <Badge variant={aiMode === "hybrid_llm" ? "emerald" : "neutral"}>
                  {aiMode === "hybrid_llm" ? "Hybrid LLM Blueprint" : "Deterministic Blueprint"}
                </Badge>
                <span className="text-xs font-medium text-[var(--text)]">{blueprint.summary}</span>
              </div>
              {Object.keys(blueprint.profile_updates).length > 0 ? (
                <p className="text-[11px] text-[var(--text-muted)] font-mono">
                  Routine rules: {Object.entries(blueprint.profile_updates).map(([k, v]) => `${k}=${String(v)}`).join(" · ")}
                </p>
              ) : null}
              {(blueprint.travel_plans || []).length > 0 ? (
                <p className="text-[11px] text-cyan-600 font-medium">
                  Travel detected: {(blueprint.travel_plans || []).map((tp) => `${tp.destination} (${tp.transport_mode})`).join(", ")}
                </p>
              ) : null}
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <label className="flex items-center gap-2 text-xs text-[var(--text-secondary)] cursor-pointer">
                <input
                  type="checkbox"
                  checked={blueprint.generate_daily_plan}
                  onChange={(e) => setBlueprint({ ...blueprint, generate_daily_plan: e.target.checked })}
                />
                Also build today&apos;s AI plan
              </label>
              <Button
                onClick={() => applyMut.mutate(blueprint)}
                disabled={selectedCount === 0 || applyMut.isPending}
              >
                {applyMut.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
                <span>Create Everything ({selectedCount})</span>
              </Button>
            </div>
          </Panel>

          <form
            className="flex flex-wrap items-center gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (refineText.trim()) refineMut.mutate();
            }}
          >
            <Input
              value={refineText}
              onChange={(e) => setRefineText(e.target.value)}
              placeholder='Tweak preview: e.g. "Drop reading, change DSA target to 100, add Sunday mock test"...'
              className="h-8 text-xs flex-1 min-w-[240px]"
            />
            <VoiceInputButton onTranscript={(t) => setRefineText((p) => (p ? `${p} ${t}` : t))} />
            <Button type="submit" variant="outline" size="sm" disabled={!refineText.trim() || refineMut.isPending}>
              {refineMut.isPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
              <span>Refine</span>
            </Button>
          </form>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {/* Trackers */}
            <Panel>
              <PanelHeader>
                <span className="flex items-center gap-2 text-sm font-semibold">
                  <ListChecks className="h-4 w-4 text-[var(--accent)]" /> Trackers ({blueprint.trackers.length})
                </span>
              </PanelHeader>
              <div className="divide-y divide-[var(--border)]">
                {blueprint.trackers.length === 0 ? (
                  <p className="p-4 text-xs text-[var(--text-muted)]">None detected.</p>
                ) : (
                  blueprint.trackers.map((t, i) => (
                    <div key={i} className="flex items-center gap-2.5 p-3 text-xs">
                      <input
                        type="checkbox"
                        checked={t.selected}
                        onChange={(e) =>
                          setBlueprint({
                            ...blueprint,
                            trackers: blueprint.trackers.map((x, j) => (j === i ? { ...x, selected: e.target.checked } : x)),
                          })
                        }
                      />
                      <Input
                        value={t.title}
                        onChange={(e) =>
                          setBlueprint({
                            ...blueprint,
                            trackers: blueprint.trackers.map((x, j) => (j === i ? { ...x, title: e.target.value } : x)),
                          })
                        }
                        className="h-7 text-xs flex-1"
                      />
                      <Badge>{t.target_value} {t.custom_unit_label || t.metric_unit}</Badge>
                    </div>
                  ))
                )}
              </div>
            </Panel>

            {/* Goals */}
            <Panel>
              <PanelHeader>
                <span className="flex items-center gap-2 text-sm font-semibold">
                  <Target className="h-4 w-4 text-violet-600" /> Goals ({blueprint.goals.length})
                </span>
              </PanelHeader>
              <div className="divide-y divide-[var(--border)]">
                {blueprint.goals.length === 0 ? (
                  <p className="p-4 text-xs text-[var(--text-muted)]">None detected.</p>
                ) : (
                  blueprint.goals.map((g, i) => (
                    <div key={i} className="p-3 space-y-1 text-xs">
                      <div className="flex items-center gap-2.5">
                        <input
                          type="checkbox"
                          checked={g.selected}
                          onChange={(e) =>
                            setBlueprint({
                              ...blueprint,
                              goals: blueprint.goals.map((x, j) => (j === i ? { ...x, selected: e.target.checked } : x)),
                            })
                          }
                        />
                        <Input
                          value={g.title}
                          onChange={(e) =>
                            setBlueprint({
                              ...blueprint,
                              goals: blueprint.goals.map((x, j) => (j === i ? { ...x, title: e.target.value } : x)),
                            })
                          }
                          className="h-7 text-xs flex-1"
                        />
                        <Badge>{g.target_value} {g.unit_label}</Badge>
                      </div>
                      {g.milestones.length > 0 ? (
                        <p className="pl-6 text-[11px] text-[var(--text-muted)]">
                          Milestones: {g.milestones.join(" · ")}
                        </p>
                      ) : null}
                    </div>
                  ))
                )}
              </div>
            </Panel>

            {/* Habits */}
            <Panel>
              <PanelHeader>
                <span className="flex items-center gap-2 text-sm font-semibold">
                  <Repeat className="h-4 w-4 text-emerald-600" /> Habits ({blueprint.habits.length})
                </span>
              </PanelHeader>
              <div className="divide-y divide-[var(--border)]">
                {blueprint.habits.length === 0 ? (
                  <p className="p-4 text-xs text-[var(--text-muted)]">None detected.</p>
                ) : (
                  blueprint.habits.map((h, i) => (
                    <div key={i} className="flex items-center gap-2.5 p-3 text-xs">
                      <input
                        type="checkbox"
                        checked={h.selected}
                        onChange={(e) =>
                          setBlueprint({
                            ...blueprint,
                            habits: blueprint.habits.map((x, j) => (j === i ? { ...x, selected: e.target.checked } : x)),
                          })
                        }
                      />
                      <Input
                        value={h.name}
                        onChange={(e) =>
                          setBlueprint({
                            ...blueprint,
                            habits: blueprint.habits.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)),
                          })
                        }
                        className="h-7 text-xs flex-1"
                      />
                      <Badge>
                        {h.frequency_type}
                        {h.tracking_type !== "boolean" ? ` · ${h.target_value}${h.unit_label || ""}` : ""}
                      </Badge>
                    </div>
                  ))
                )}
              </div>
            </Panel>

            {/* Projects */}
            <Panel>
              <PanelHeader>
                <span className="flex items-center gap-2 text-sm font-semibold">
                  <FolderKanban className="h-4 w-4 text-indigo-600" /> Projects ({blueprint.projects.length})
                </span>
              </PanelHeader>
              <div className="divide-y divide-[var(--border)]">
                {blueprint.projects.length === 0 ? (
                  <p className="p-4 text-xs text-[var(--text-muted)]">None detected.</p>
                ) : (
                  blueprint.projects.map((p, i) => (
                    <div key={i} className="p-3 space-y-1 text-xs">
                      <div className="flex items-center gap-2.5">
                        <input
                          type="checkbox"
                          checked={p.selected}
                          onChange={(e) =>
                            setBlueprint({
                              ...blueprint,
                              projects: blueprint.projects.map((x, j) => (j === i ? { ...x, selected: e.target.checked } : x)),
                            })
                          }
                        />
                        <Input
                          value={p.name}
                          onChange={(e) =>
                            setBlueprint({
                              ...blueprint,
                              projects: blueprint.projects.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)),
                            })
                          }
                          className="h-7 text-xs flex-1"
                        />
                        <Badge>{p.priority}</Badge>
                      </div>
                      {p.milestones.length > 0 ? (
                        <p className="pl-6 text-[11px] text-[var(--text-muted)]">
                          Milestones: {p.milestones.join(" · ")}
                        </p>
                      ) : null}
                    </div>
                  ))
                )}
              </div>
            </Panel>
          </div>

          {/* Tasks */}
          <Panel>
            <PanelHeader>
              <span className="flex items-center gap-2 text-sm font-semibold">
                <CheckSquare className="h-4 w-4 text-amber-500" /> Tasks ({blueprint.tasks.length})
              </span>
            </PanelHeader>
            <div className="divide-y divide-[var(--border)]">
              {blueprint.tasks.length === 0 ? (
                <p className="p-4 text-xs text-[var(--text-muted)]">None detected.</p>
              ) : (
                blueprint.tasks.map((tk, i) => (
                  <div key={i} className="flex flex-wrap items-center gap-2.5 p-3 text-xs">
                    <input
                      type="checkbox"
                      checked={tk.selected}
                      onChange={(e) =>
                        setBlueprint({
                          ...blueprint,
                          tasks: blueprint.tasks.map((x, j) => (j === i ? { ...x, selected: e.target.checked } : x)),
                        })
                      }
                    />
                    <Input
                      value={tk.title}
                      onChange={(e) =>
                        setBlueprint({
                          ...blueprint,
                          tasks: blueprint.tasks.map((x, j) => (j === i ? { ...x, title: e.target.value } : x)),
                        })
                      }
                      className="h-7 text-xs flex-1 min-w-[200px]"
                    />
                    {tk.project_name ? <Badge variant="blue">{tk.project_name}</Badge> : null}
                    <Badge>{tk.priority}</Badge>
                    {tk.due_date ? <span className="font-mono text-[11px] text-[var(--text-muted)]">{tk.due_date}</span> : null}
                    {tk.estimated_minutes ? <span className="font-mono text-[11px] text-[var(--text-muted)]">{tk.estimated_minutes}m</span> : null}
                  </div>
                ))
              )}
            </div>
          </Panel>
        </div>
      ) : null}
    </div>
  );
}
