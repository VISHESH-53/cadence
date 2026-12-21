"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Loader2, Send, SkipForward, Sparkles } from "lucide-react";
import { useRouter } from "next/navigation";
import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { Panel, PanelHeader, ProgressBar } from "@/components/ui/primitives";
import { AIStatusBanner } from "@/features/ai/ai-status-banner";
import { cn } from "@/lib/utils";
import { aiApi } from "@/services/ai-api";
import type { AIMessage, AIStatus, OnboardingStartResponse } from "@/types/ai-lifeos";

const STEP_LABELS = [
  "Profile",
  "Ambitions",
  "Routine",
  "Preferences",
  "Travel",
  "Responsibilities",
];

export default function AIOnboardingPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [session, setSession] = useState<OnboardingStartResponse | null>(null);
  const [messages, setMessages] = useState<AIMessage[]>([]);
  const [snapshot, setSnapshot] = useState<Record<string, Record<string, unknown>>>({});
  const [step, setStep] = useState(0);
  const [totalSteps, setTotalSteps] = useState(6);
  const [optional, setOptional] = useState(false);
  const [done, setDone] = useState(false);
  const [input, setInput] = useState("");
  const [syncExisting, setSyncExisting] = useState(true);
  const [status, setStatus] = useState<AIStatus | null>(null);
  const [loadingInit, setLoadingInit] = useState(true);

  useEffect(() => {
    let active = true;
    Promise.all([aiApi.status(), aiApi.startOnboarding()])
      .then(([st, start]) => {
        if (!active) return;
        setStatus(st);
        setSession(start);
        setMessages(start.messages);
        setSnapshot(start.extracted_summary || {});
        setStep(start.step);
        setTotalSteps(start.total_steps);
        setOptional(start.optional);
        setDone(start.step >= start.total_steps);
      })
      .catch((err) => {
        if (active) toast.error(err instanceof Error ? err.message : "Could not start onboarding.");
      })
      .finally(() => {
        if (active) setLoadingInit(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const sendMut = useMutation({
    mutationFn: (vars: { message?: string; skip?: boolean }) => {
      if (!session) throw new Error("Onboarding not initialized.");
      return aiApi.sendOnboardingMessage({
        conversation_id: session.conversation_id,
        message: vars.message,
        skip: vars.skip,
      });
    },
    onSuccess: async (res, vars) => {
      const nowIso = new Date().toISOString();
      setMessages((prev) => [
        ...prev,
        {
          id: `u_${Date.now()}`,
          conversation_id: res.conversation_id,
          role: "user",
          content: vars.skip ? "[Skipped optional question]" : vars.message || "",
          metadata_json: null,
          created_at: nowIso,
        },
        {
          id: `a_${Date.now() + 1}`,
          conversation_id: res.conversation_id,
          role: "assistant",
          content: res.reply,
          metadata_json: null,
          created_at: nowIso,
        },
      ]);
      setStep(res.step);
      setTotalSteps(res.total_steps);
      setOptional(res.optional);
      setDone(res.done);
      setSnapshot(res.profile_snapshot || {});
      setInput("");
      await queryClient.invalidateQueries({ queryKey: ["ai-profile"] });
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not save answer."),
  });

  const completeMut = useMutation({
    mutationFn: () => aiApi.completeOnboarding(syncExisting),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["ai-profile"] });
      toast.success("AI Profile saved and synced!");
      router.push("/ai-profile");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not finalize profile."),
  });

  const pct = Math.min(100, Math.round((step / Math.max(1, totalSteps)) * 100));

  return (
    <div className="space-y-5">
      <PageHeader
        title="Let AI understand your life"
        description="Explain your routine, goals, and preferences once — one short question at a time."
        actions={
          <Button variant="outline" size="sm" onClick={() => router.push("/ai-profile")}>
            View My AI Profile
          </Button>
        }
      />

      <AIStatusBanner status={status} />

      <Panel className="p-4 space-y-2.5">
        <div className="flex items-center justify-between text-xs">
          <span className="font-medium text-[var(--text)]">
            {done ? "All steps covered" : `Step ${Math.min(step + 1, totalSteps)} of ${totalSteps}: ${STEP_LABELS[step] || "Finish"}`}
          </span>
          <span className="font-mono text-[var(--text-muted)] tabular-nums">{pct}%</span>
        </div>
        <ProgressBar value={pct} className="h-1.5" />
        <div className="flex flex-wrap gap-1.5 pt-1">
          {STEP_LABELS.map((lbl, idx) => (
            <Badge
              key={lbl}
              variant={idx < step ? "emerald" : idx === step && !done ? "blue" : "neutral"}
            >
              {lbl}
            </Badge>
          ))}
        </div>
      </Panel>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Panel className="lg:col-span-8 flex flex-col min-h-[460px]">
          <PanelHeader>
            <div className="flex items-center gap-2 text-sm font-semibold text-[var(--text)]">
              <Sparkles className="h-4 w-4 text-[var(--accent)]" />
              <span>Guided Conversation</span>
            </div>
            {session ? (
              <Badge variant={session.ai_mode === "hybrid_llm" ? "emerald" : "neutral"}>
                {session.ai_mode === "hybrid_llm" ? "LLM active" : "Structured interview"}
              </Badge>
            ) : null}
          </PanelHeader>

          <div className="flex-1 overflow-y-auto p-5 space-y-3 max-h-[420px]">
            {loadingInit ? (
              <div className="flex items-center justify-center py-16 text-xs text-[var(--text-muted)]">
                <Loader2 className="h-4 w-4 animate-spin mr-2" /> Starting conversation...
              </div>
            ) : (
              messages.map((m) => (
                <div
                  key={m.id}
                  className={cn(
                    "max-w-[85%] rounded-lg px-3.5 py-2.5 text-xs leading-relaxed border",
                    m.role === "assistant"
                      ? "bg-[var(--surface-subtle)] border-[var(--border)] text-[var(--text)]"
                      : "ml-auto bg-[var(--accent)] border-[var(--accent)] text-white"
                  )}
                >
                  {m.content}
                </div>
              ))
            )}
          </div>

          <div className="border-t border-[var(--border)] p-4">
            {done ? (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <label className="flex items-center gap-2 text-xs text-[var(--text-secondary)] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={syncExisting}
                    onChange={(e) => setSyncExisting(e.target.checked)}
                    className="rounded border-[var(--border-strong)]"
                  />
                  Connect existing Cadence tasks, goals, habits &amp; projects
                </label>
                <Button onClick={() => completeMut.mutate()} disabled={completeMut.isPending}>
                  {completeMut.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
                  <span>Finish &amp; Sync</span>
                </Button>
              </div>
            ) : (
              <form
                className="space-y-2.5"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!input.trim()) return;
                  sendMut.mutate({ message: input.trim() });
                }}
              >
                <Textarea
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Type naturally — e.g. Wake at 7am, college 08:00-16:00, commute 30 min, gym at 19:00..."
                  className="min-h-[72px] text-xs"
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      if (input.trim()) sendMut.mutate({ message: input.trim() });
                    }
                  }}
                />
                <div className="flex items-center justify-between gap-2">
                  {optional ? (
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      disabled={sendMut.isPending}
                      onClick={() => sendMut.mutate({ skip: true })}
                    >
                      <SkipForward className="h-3.5 w-3.5" /> Skip optional question
                    </Button>
                  ) : (
                    <span className="text-[11px] text-[var(--text-muted)]">You can edit every detail later in My AI Profile.</span>
                  )}
                  <Button type="submit" size="sm" disabled={!input.trim() || sendMut.isPending}>
                    {sendMut.isPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                    <span>Continue</span>
                  </Button>
                </div>
              </form>
            )}
          </div>
        </Panel>

        <Panel className="lg:col-span-4 h-fit">
          <PanelHeader>
            <h2 className="text-sm font-semibold text-[var(--text)]">Saved Context Preview</h2>
          </PanelHeader>
          <div className="p-4 space-y-3 text-xs">
            {Object.entries(snapshot).every(([, v]) => !v || Object.keys(v).length === 0) ? (
              <p className="text-[var(--text-muted)]">
                Structured routine and preferences extracted from your answers will appear here immediately.
              </p>
            ) : (
              Object.entries(snapshot).map(([section, fields]) =>
                fields && Object.keys(fields).length > 0 ? (
                  <div key={section} className="space-y-1">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                      {section.replace(/_/g, " ")}
                    </p>
                    <div className="rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] p-2.5 space-y-1">
                      {Object.entries(fields).map(([k, val]) => (
                        <div key={k} className="flex justify-between gap-2">
                          <span className="text-[var(--text-muted)]">{k.replace(/_/g, " ")}:</span>
                          <span className="text-right font-medium text-[var(--text)] truncate max-w-[160px]">
                            {String(val)}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : null
              )
            )}
          </div>
        </Panel>
      </div>
    </div>
  );
}
