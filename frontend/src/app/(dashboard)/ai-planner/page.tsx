"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  Calendar,
  CalendarPlus,
  Check,
  CheckCircle2,
  Lock,
  Moon,
  Plane,
  RefreshCw,
  Sparkles,
  Sun,
  Trash2,
  Unlock,
} from "lucide-react";
import Link from "next/link";
import React, { useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Label, SelectField, Textarea } from "@/components/ui/input";
import { Panel, PanelHeader } from "@/components/ui/primitives";
import { VoiceInputButton } from "@/components/ui/voice-input";
import { AIStatusBanner } from "@/features/ai/ai-status-banner";
import { cn } from "@/lib/utils";
import { aiApi } from "@/services/ai-api";
import type { TransportMode } from "@/types/ai-lifeos";

const TYPE_STYLE: Record<string, string> = {
  fixed_event: "border-l-blue-600 bg-blue-50/40 dark:bg-blue-950/20",
  travel: "border-l-cyan-600 bg-cyan-50/50 dark:bg-cyan-950/20",
  deep_work: "border-l-violet-600 bg-violet-50/40 dark:bg-violet-950/20",
  task: "border-l-amber-500 bg-amber-50/40 dark:bg-amber-950/20",
  habit: "border-l-emerald-600 bg-emerald-50/40 dark:bg-emerald-950/20",
  goal: "border-l-indigo-600 bg-indigo-50/40 dark:bg-indigo-950/20",
  routine: "border-l-zinc-400 bg-[var(--surface-subtle)]",
  meal: "border-l-zinc-300 bg-[var(--surface-subtle)]",
  break: "border-l-emerald-300 bg-[var(--surface)]",
  buffer: "border-l-slate-400 bg-[var(--surface-subtle)]/50",
  free: "border-l-sky-400 bg-sky-50/30 dark:bg-sky-950/15",
  review: "border-l-slate-500 bg-[var(--surface-subtle)]",
};

const MORNING_CHIPS = [
  "Wake at 8am, sleep at 11pm, 2 hours ML revision at 10am, lunch at 1pm",
  "Light recovery day — skip gym, keep focus sessions gentle",
  "Exam sprint: wake at 7am, 3 hours DSA from 9am to 12pm, skip office",
];

function fmtTime(iso: string, tz: string) {
  try {
    return new Date(iso).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
      timeZone: tz || "UTC",
    });
  } catch {
    return iso.slice(11, 16);
  }
}

export default function AIPlannerPage() {
  const queryClient = useQueryClient();
  const todayLocal = new Date().toISOString().slice(0, 10);
  const [selectedDate, setSelectedDate] = useState(todayLocal);
  const [morningPrompt, setMorningPrompt] = useState("");
  const [rescheduleReason, setRescheduleReason] = useState("");
  const [energy, setEnergy] = useState<"low" | "normal" | "high">("normal");

  // Travel input
  const [travelDest, setTravelDest] = useState("");
  const [travelDateTime, setTravelDateTime] = useState("");
  const [travelMode, setTravelMode] = useState<TransportMode>("train");
  const [travelMins, setTravelMins] = useState("");

  // Evening review form
  const [accText, setAccText] = useState("");
  const [intText, setIntText] = useState("");
  const [adjText, setAdjText] = useState("");
  const [energyRating, setEnergyRating] = useState("3");

  const { data: status } = useQuery({ queryKey: ["ai-status"], queryFn: () => aiApi.status() });
  const { data: plan } = useQuery({
    queryKey: ["ai-plan", selectedDate],
    queryFn: async () => {
      try {
        if (selectedDate === todayLocal) {
          return await aiApi.getTodayPlan(true);
        }
        return await aiApi.getPlanByDate(selectedDate);
      } catch {
        return null;
      }
    },
  });
  const { data: travels = [] } = useQuery({
    queryKey: ["ai-travel"],
    queryFn: () => aiApi.listTravel(),
  });

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["ai-plan"] });
    queryClient.invalidateQueries({ queryKey: ["ai-travel"] });
    queryClient.invalidateQueries({ queryKey: ["calendar"] });
  };

  const genMut = useMutation({
    mutationFn: () =>
      aiApi.generatePlan({
        plan_date: selectedDate,
        morning_prompt: morningPrompt.trim() || undefined,
        energy_level: energy,
        hour_by_hour: true,
        auto_from_history: true,
      }),
    onSuccess: (res) => {
      invalidate();
      const src =
        res.context_snapshot?.plan_source === "morning_prompt"
          ? "from your morning prompt"
          : "from your recent history";
      toast.success(`Full hour-by-hour day built ${src}.`);
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not generate plan."),
  });

  const approveMut = useMutation({
    mutationFn: () => aiApi.approvePlan(selectedDate),
    onSuccess: () => {
      invalidate();
      toast.success("Daily plan approved!");
    },
  });

  const rescheduleMut = useMutation({
    mutationFn: () =>
      aiApi.reschedulePlan({
        plan_date: selectedDate,
        reason: rescheduleReason.trim(),
        energy_level: energy,
      }),
    onSuccess: () => {
      setRescheduleReason("");
      invalidate();
      toast.success("Revised schedule proposed — review changes before approving.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Reschedule failed."),
  });

  const blockMut = useMutation({
    mutationFn: (vars: { id: string; is_locked?: boolean; status?: string; start_time?: string; end_time?: string }) =>
      aiApi.updatePlan(selectedDate, { blocks: [vars] }),
    onSuccess: () => invalidate(),
  });

  const pushCalMut = useMutation({
    mutationFn: () => aiApi.pushPlanToCalendar(selectedDate),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["calendar"] });
      toast.success(res.message);
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not mirror to calendar."),
  });

  const nudgeBlock = (b: { id: string; start_time: string; end_time: string }, deltaMins: number) => {
    const ns = new Date(new Date(b.start_time).getTime() + deltaMins * 60_000).toISOString();
    const ne = new Date(new Date(b.end_time).getTime() + deltaMins * 60_000).toISOString();
    blockMut.mutate({ id: b.id, start_time: ns, end_time: ne });
  };

  const addTravelMut = useMutation({
    mutationFn: () =>
      aiApi.createTravel({
        title: `Trip to ${travelDest.trim()}`,
        destination: travelDest.trim(),
        departure_time: new Date(travelDateTime).toISOString(),
        transport_mode: travelMode,
        duration_minutes: travelMins ? Number(travelMins) : null,
        create_calendar_event: true,
      }),
    onSuccess: () => {
      setTravelDest("");
      setTravelDateTime("");
      setTravelMins("");
      invalidate();
      toast.success("Travel plan added. Click Generate/Regenerate to adapt your schedule.");
    },
  });

  const delTravelMut = useMutation({
    mutationFn: (id: string) => aiApi.deleteTravel(id),
    onSuccess: () => invalidate(),
  });

  const reviewMut = useMutation({
    mutationFn: () =>
      aiApi.createDailyReview({
        review_date: selectedDate,
        accomplished: accText,
        not_completed: "",
        interruptions: intText,
        energy_rating: Number(energyRating),
        tomorrow_adjustment: adjText,
      }),
    onSuccess: (res) => {
      setAccText("");
      setIntText("");
      setAdjText("");
      toast.success(res.summary_text);
      queryClient.invalidateQueries({ queryKey: ["ai-profile"] });
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Daily Planner"
        description="Hybrid constraint-validated schedule adapting around your routine, tasks, events, habits, and travel."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Input
              type="date"
              aria-label="Plan date"
              value={selectedDate}
              onChange={(e) => setSelectedDate(e.target.value)}
              className="h-8 w-36 text-xs"
            />
            <SelectField
              aria-label="Energy level"
              value={energy}
              onChange={(e) => setEnergy(e.target.value as "low" | "normal" | "high")}
              className="h-8 w-28 text-xs"
            >
              <option value="low">Low energy</option>
              <option value="normal">Normal</option>
              <option value="high">High energy</option>
            </SelectField>
            <Button size="sm" onClick={() => genMut.mutate()} disabled={genMut.isPending}>
              {plan ? <RefreshCw className="h-3.5 w-3.5" /> : <Sparkles className="h-3.5 w-3.5" />}
              <span>{plan ? "Regenerate" : "Generate plan"}</span>
            </Button>
          </div>
        }
      />

      <AIStatusBanner status={status} />

      {/* Morning Prompt / Auto-Plan From History */}
      <Panel className="p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs font-semibold text-[var(--text)]">
            <Sun className="h-4 w-4 text-amber-500" />
            <span>Morning check-in · Every waking hour planned automatically</span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {MORNING_CHIPS.map((chip) => (
              <button
                key={chip}
                type="button"
                onClick={() => setMorningPrompt(chip)}
                className="rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] px-2 py-0.5 text-[10px] text-[var(--text-secondary)] hover:text-[var(--text)] hover:border-[var(--border-strong)] cursor-pointer"
              >
                {chip.length > 36 ? `${chip.slice(0, 36)}…` : chip}
              </button>
            ))}
          </div>
        </div>
        <div className="flex flex-col sm:flex-row gap-2">
          <Textarea
            value={morningPrompt}
            onChange={(e) => setMorningPrompt(e.target.value)}
            placeholder='Optional: specify today ("wake at 8am, 2 hours ML revision at 10am, lunch at 1pm, skip gym, sleep at 11pm") — or leave blank to auto-build every hour from your history.'
            className="min-h-[54px] text-xs flex-1"
          />
          <div className="flex sm:flex-col justify-end gap-2 shrink-0">
            <VoiceInputButton
              onTranscript={(t) => setMorningPrompt((p) => (p ? `${p} ${t}` : t))}
            />
            <Button size="sm" onClick={() => genMut.mutate()} disabled={genMut.isPending}>
              <Sparkles className="h-3.5 w-3.5" />
              <span>{morningPrompt.trim() ? "Build from prompt" : "Auto-plan day"}</span>
            </Button>
          </div>
        </div>
      </Panel>

      {/* Daily briefing + warnings + approve */}
      {plan ? (
        <Panel className="p-4 space-y-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1 max-w-3xl">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={plan.status === "approved" ? "emerald" : "amber"} className="capitalize">
                  {plan.status}
                </Badge>
                <Badge variant="blue">
                  {plan.context_snapshot?.plan_source === "morning_prompt"
                    ? "Morning prompt"
                    : "From your history"}
                </Badge>
                <span className="font-mono text-[11px] text-[var(--text-muted)]">
                  {plan.plan_summary} · {plan.timezone} · {plan.generated_by}
                </span>
              </div>
              <p className="text-xs leading-relaxed text-[var(--text)]">{plan.briefing_text}</p>
              {(() => {
                const hi = plan.context_snapshot?.history_insights as
                  | {
                      peak_focus_hour?: number | null;
                      avg_energy_rating?: number | null;
                      top_productive_domains?: string[];
                    }
                  | undefined;
                if (!hi) return null;
                const notes: string[] = [];
                if (hi.peak_focus_hour !== undefined && hi.peak_focus_hour !== null) {
                  notes.push(`Peak focus hour: ${String(hi.peak_focus_hour).padStart(2, "0")}:00`);
                }
                if (hi.avg_energy_rating !== undefined && hi.avg_energy_rating !== null) {
                  notes.push(`Recent avg energy: ${hi.avg_energy_rating}/5`);
                }
                if (hi.top_productive_domains?.length) {
                  notes.push(`Top productive sites: ${hi.top_productive_domains.join(", ")}`);
                }
                return notes.length ? (
                  <p className="text-[11px] text-[var(--text-muted)]">
                    History signals used: {notes.join(" · ")}
                  </p>
                ) : null;
              })()}
            </div>
            <div className="flex flex-wrap gap-2">
              {plan.status !== "approved" ? (
                <Button size="sm" onClick={() => approveMut.mutate()} disabled={approveMut.isPending}>
                  <CheckCircle2 className="h-3.5 w-3.5" /> Approve plan
                </Button>
              ) : null}
              <Button variant="outline" size="sm" onClick={() => pushCalMut.mutate()} disabled={pushCalMut.isPending}>
                <CalendarPlus className="h-3.5 w-3.5" /> Push to Calendar
              </Button>
              <Button asChild variant="outline" size="sm">
                <Link href="/ai-assistant">Ask AI</Link>
              </Button>
            </div>
          </div>

          {plan.validation_warnings.length > 0 ? (
            <div className="space-y-1 pt-1">
              {plan.validation_warnings.map((w, i) => (
                <div
                  key={i}
                  className="flex items-center gap-2 rounded-md border border-amber-200 dark:border-amber-900/60 bg-[var(--warning-soft)] px-2.5 py-1.5 text-[11px] text-[var(--text)]"
                >
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-[var(--warning)]" />
                  <span>{w.message}</span>
                </div>
              ))}
            </div>
          ) : null}

          {plan.latest_diff ? (
            <div className="rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] p-2.5 text-[11px] space-y-1">
              <p className="font-semibold text-[var(--text)]">
                Latest change diff ({plan.latest_diff.reason})
              </p>
              <p className="text-[var(--text-secondary)]">
                Added: {plan.latest_diff.added?.length || 0} · Removed: {plan.latest_diff.removed?.length || 0} · Moved: {plan.latest_diff.moved?.length || 0}
              </p>
            </div>
          ) : null}
        </Panel>
      ) : null}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Visual Timeline */}
        <Panel className="lg:col-span-7">
          <PanelHeader>
            <div className="flex items-center gap-2 text-sm font-semibold text-[var(--text)]">
              <Calendar className="h-4 w-4 text-[var(--accent)]" />
              <span>Schedule Timeline</span>
            </div>
            <span className="text-[11px] text-[var(--text-muted)]">
              Lock blocks to preserve them across regenerations
            </span>
          </PanelHeader>
          <div className="divide-y divide-[var(--border)]">
            {!plan || plan.blocks.length === 0 ? (
              <div className="p-8 text-center space-y-3 text-xs text-[var(--text-muted)]">
                <p>No AI schedule generated for {selectedDate} yet.</p>
                <Button size="sm" onClick={() => genMut.mutate()} disabled={genMut.isPending}>
                  <Sparkles className="h-3.5 w-3.5" /> Generate personalized plan
                </Button>
              </div>
            ) : (
              plan.blocks.map((b, idx) => {
                const prev = idx > 0 ? plan.blocks[idx - 1] : null;
                const gapMins = prev
                  ? Math.round((new Date(b.start_time).getTime() - new Date(prev.end_time).getTime()) / 60_000)
                  : 0;
                const gapLabel =
                  gapMins >= 60
                    ? `${Math.floor(gapMins / 60)}h ${gapMins % 60 ? `${gapMins % 60}m ` : ""}free buffer`
                    : `${gapMins}m free buffer`;
                return (
                <React.Fragment key={b.id}>
                  {gapMins >= 20 ? (
                    <div className="px-4 py-1.5 bg-[var(--surface-subtle)]/40 text-[10px] font-mono text-[var(--text-muted)] text-center">
                      — {gapLabel} —
                    </div>
                  ) : null}
                  <div
                    className={cn(
                      "flex items-start justify-between gap-3 border-l-4 px-4 py-3 text-xs",
                      TYPE_STYLE[b.activity_type] || "border-l-zinc-400"
                    )}
                  >
                  <div className="flex items-start gap-3 min-w-0">
                    <button
                      type="button"
                      aria-label={`Toggle block complete ${b.title}`}
                      onClick={() =>
                        blockMut.mutate({
                          id: b.id,
                          status: b.status === "completed" ? "planned" : "completed",
                        })
                      }
                      className={cn(
                        "mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded border cursor-pointer",
                        b.status === "completed"
                          ? "border-[var(--success)] bg-[var(--success)] text-white"
                          : "border-[var(--border-strong)] bg-[var(--surface)]"
                      )}
                    >
                      {b.status === "completed" ? <Check className="h-3 w-3" /> : null}
                    </button>
                    <div className="min-w-0">
                      <p className={cn("font-medium text-[var(--text)]", b.status === "completed" ? "line-through text-[var(--text-muted)]" : "")}>
                        {b.title}
                      </p>
                      <p className="text-[11px] text-[var(--text-muted)] font-mono tabular-nums">
                        {fmtTime(b.start_time, plan.timezone)} – {fmtTime(b.end_time, plan.timezone)} · {b.activity_type.replace("_", " ")}
                        {b.description ? ` · ${b.description}` : ""}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      type="button"
                      title="Move 15 min earlier"
                      aria-label="Move block 15 minutes earlier"
                      onClick={() => nudgeBlock(b, -15)}
                      className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--surface-hover)] hover:text-[var(--text)] cursor-pointer"
                    >
                      <ArrowUp className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      title="Move 15 min later"
                      aria-label="Move block 15 minutes later"
                      onClick={() => nudgeBlock(b, 15)}
                      className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--surface-hover)] hover:text-[var(--text)] cursor-pointer"
                    >
                      <ArrowDown className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      aria-label={b.is_locked ? "Unlock block" : "Lock block"}
                      onClick={() => blockMut.mutate({ id: b.id, is_locked: !b.is_locked })}
                      className={cn(
                        "rounded p-1 hover:bg-[var(--surface-hover)] cursor-pointer",
                        b.is_locked ? "text-[var(--accent)]" : "text-[var(--text-muted)]"
                      )}
                    >
                      {b.is_locked ? <Lock className="h-3.5 w-3.5" /> : <Unlock className="h-3.5 w-3.5" />}
                    </button>
                  </div>
                  </div>
                </React.Fragment>
                );
              })
            )}
          </div>
        </Panel>

        {/* Adaptation, Travel & Evening Review */}
        <div className="lg:col-span-5 space-y-5">
          {/* Dynamic Reschedule */}
          <Panel>
            <PanelHeader>
              <h2 className="text-sm font-semibold text-[var(--text)]">Adapt My Day</h2>
            </PanelHeader>
            <form
              className="p-4 space-y-2.5"
              onSubmit={(e) => {
                e.preventDefault();
                if (rescheduleReason.trim()) rescheduleMut.mutate();
              }}
            >
              <Textarea
                value={rescheduleReason}
                onChange={(e) => setRescheduleReason(e.target.value)}
                placeholder='e.g. "I woke up two hours late", "Skipping gym today", "Feeling tired"...'
                className="min-h-[60px] text-xs"
              />
              <Button type="submit" variant="outline" size="sm" className="w-full" disabled={!rescheduleReason.trim() || rescheduleMut.isPending}>
                <RefreshCw className="h-3.5 w-3.5" /> Propose revised schedule
              </Button>
            </form>
          </Panel>

          {/* Travel Plans */}
          <Panel>
            <PanelHeader>
              <div className="flex items-center gap-1.5 text-sm font-semibold text-[var(--text)]">
                <Plane className="h-4 w-4 text-cyan-600" />
                <span>Travel Commitments ({travels.length})</span>
              </div>
            </PanelHeader>
            <div className="p-4 border-b border-[var(--border)] space-y-2">
              <div className="grid grid-cols-2 gap-2">
                <Input value={travelDest} onChange={(e) => setTravelDest(e.target.value)} placeholder="Destination (e.g. Bhopal)" className="h-8 text-xs" />
                <SelectField value={travelMode} onChange={(e) => setTravelMode(e.target.value as TransportMode)} className="h-8 text-xs">
                  <option value="train">Train</option>
                  <option value="flight">Flight</option>
                  <option value="drive">Drive</option>
                  <option value="transit">Transit</option>
                  <option value="other">Other</option>
                </SelectField>
                <Input type="datetime-local" value={travelDateTime} onChange={(e) => setTravelDateTime(e.target.value)} className="h-8 text-xs" aria-label="Departure time" />
                <Input type="number" min={1} value={travelMins} onChange={(e) => setTravelMins(e.target.value)} placeholder="Duration min (optional)" className="h-8 text-xs" />
              </div>
              <Button
                size="sm"
                variant="outline"
                className="w-full"
                disabled={!travelDest.trim() || !travelDateTime || addTravelMut.isPending}
                onClick={() => addTravelMut.mutate()}
              >
                Add travel plan
              </Button>
            </div>
            <div className="divide-y divide-[var(--border)]">
              {travels.length === 0 ? (
                <p className="px-4 py-4 text-center text-xs text-[var(--text-muted)]">No travel plans logged.</p>
              ) : (
                travels.map((tr) => (
                  <div key={tr.id} className="flex items-start justify-between gap-2 px-4 py-2.5 text-xs">
                    <div className="min-w-0 space-y-0.5">
                      <p className="font-medium text-[var(--text)]">{tr.title} ({tr.transport_mode})</p>
                      <p className="text-[11px] text-[var(--text-muted)]">
                        {tr.departure_time.slice(0, 16).replace("T", " ")} ·{" "}
                        {tr.duration_minutes ? `${tr.duration_minutes}m (${tr.duration_source})` : "duration unknown"}
                      </p>
                      {tr.conflicts.length > 0 ? (
                        <p className="text-[11px] text-[var(--warning)]">
                          Conflicts with: {tr.conflicts.map((c) => c.title).join(", ")}
                        </p>
                      ) : null}
                    </div>
                    <Button variant="ghost" size="iconSm" aria-label="Delete travel" onClick={() => delTravelMut.mutate(tr.id)}>
                      <Trash2 className="h-3.5 w-3.5 text-[var(--destructive)]" />
                    </Button>
                  </div>
                ))
              )}
            </div>
          </Panel>

          {/* Evening Review */}
          <Panel>
            <PanelHeader>
              <div className="flex items-center gap-1.5 text-sm font-semibold text-[var(--text)]">
                <Moon className="h-4 w-4 text-[var(--accent)]" />
                <span>Evening Review</span>
              </div>
            </PanelHeader>
            <form
              className="p-4 space-y-2.5 text-xs"
              onSubmit={(e) => {
                e.preventDefault();
                reviewMut.mutate();
              }}
            >
              <Input value={accText} onChange={(e) => setAccText(e.target.value)} placeholder="What did you accomplish today?" className="h-8 text-xs" />
              <Input value={intText} onChange={(e) => setIntText(e.target.value)} placeholder="What interrupted your schedule?" className="h-8 text-xs" />
              <Input value={adjText} onChange={(e) => setAdjText(e.target.value)} placeholder="Anything to change tomorrow?" className="h-8 text-xs" />
              <div className="flex items-center justify-between gap-2">
                <Label htmlFor="ev-energy">Energy (1–5)</Label>
                <SelectField id="ev-energy" value={energyRating} onChange={(e) => setEnergyRating(e.target.value)} className="h-8 w-20 text-xs">
                  {[1, 2, 3, 4, 5].map((n) => (
                    <option key={n} value={n}>{n}</option>
                  ))}
                </SelectField>
              </div>
              <Button type="submit" size="sm" className="w-full" disabled={reviewMut.isPending}>
                Save evening review
              </Button>
            </form>
          </Panel>
        </div>
      </div>
    </div>
  );
}
