"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, Loader2, MessageSquarePlus, Send, Sparkles, Trash2, Wand2 } from "lucide-react";
import Link from "next/link";
import React, { useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { Panel, PanelHeader } from "@/components/ui/primitives";
import { VoiceInputButton } from "@/components/ui/voice-input";
import { AIStatusBanner } from "@/features/ai/ai-status-banner";
import { cn } from "@/lib/utils";
import { aiApi } from "@/services/ai-api";
import type { AIMessage, ProposedAction } from "@/types/ai-lifeos";

function renderFormattedText(text: string): React.ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={idx} className="font-semibold">{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code key={idx} className="rounded bg-black/5 dark:bg-white/10 px-1 py-0.5 font-mono text-[11px]">
          {part.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

const SUGGESTED = [
  "Plan my day",
  "What should I focus on today?",
  "I prefer studying in the morning",
  "I'm travelling to Bengaluru tomorrow by train",
  "What am I neglecting based on my goals?",
  "Plan my next week",
];

export default function AIAssistantPage() {
  const queryClient = useQueryClient();
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<AIMessage[]>([]);
  const [pendingActions, setPendingActions] = useState<ProposedAction[]>([]);
  const [executedIds, setExecutedIds] = useState<Record<string, boolean>>({});
  const [input, setInput] = useState("");
  const [streamingReply, setStreamingReply] = useState<string | null>(null);

  const { data: status } = useQuery({ queryKey: ["ai-status"], queryFn: () => aiApi.status() });
  const { data: convs = [] } = useQuery({
    queryKey: ["ai-conversations"],
    queryFn: () => aiApi.listConversations(),
  });

  const loadConv = async (id: string) => {
    try {
      const detail = await aiApi.getConversation(id);
      setActiveConvId(detail.id);
      setMessages(detail.messages);
      setPendingActions([]);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not load conversation.");
    }
  };

  const chatMut = useMutation({
    mutationFn: async (text: string) => {
      setStreamingReply("");
      return aiApi.streamChat(
        { conversation_id: activeConvId || undefined, message: text },
        (partial) => setStreamingReply(partial)
      );
    },
    onSuccess: async (res) => {
      setStreamingReply(null);
      setActiveConvId(res.conversation_id);
      setMessages(res.messages);
      setPendingActions(res.proposed_actions || []);
      setInput("");
      await queryClient.invalidateQueries({ queryKey: ["ai-conversations"] });
    },
    onError: (err) => {
      setStreamingReply(null);
      toast.error(err instanceof Error ? err.message : "Assistant request failed.");
    },
  });

  const execMut = useMutation({
    mutationFn: (act: ProposedAction) =>
      aiApi.executeAction({ action_type: act.action_type, payload: act.payload }),
    onSuccess: async (res, act) => {
      setExecutedIds((p) => ({ ...p, [act.action_id]: true }));
      toast.success(res.message);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["ai-profile"] }),
        queryClient.invalidateQueries({ queryKey: ["ai-plan"] }),
        queryClient.invalidateQueries({ queryKey: ["tasks"] }),
        queryClient.invalidateQueries({ queryKey: ["calendar"] }),
        queryClient.invalidateQueries({ queryKey: ["ai-travel"] }),
      ]);
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Action failed."),
  });

  const delConvMut = useMutation({
    mutationFn: (id: string) => aiApi.deleteConversation(id),
    onSuccess: (_res, id) => {
      if (activeConvId === id) {
        setActiveConvId(null);
        setMessages([]);
        setPendingActions([]);
      }
      queryClient.invalidateQueries({ queryKey: ["ai-conversations"] });
    },
  });

  return (
    <div className="space-y-5">
      <PageHeader
        title="AI Assistant"
        description="Context-aware assistant wired to your tasks, goals, habits, calendar, and travel plans."
        actions={
          <div className="flex gap-2">
            <Button asChild size="sm">
              <Link href="/ai-setup">
                <Wand2 className="h-3.5 w-3.5" /> 1-Prompt Setup
              </Link>
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setActiveConvId(null);
                setMessages([]);
                setPendingActions([]);
              }}
            >
              <MessageSquarePlus className="h-3.5 w-3.5" /> New chat
            </Button>
          </div>
        }
      />

      <AIStatusBanner status={status} />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Conversation history */}
        <Panel className="lg:col-span-3 h-fit">
          <PanelHeader>
            <h2 className="text-xs font-semibold text-[var(--text)]">History</h2>
          </PanelHeader>
          <div className="divide-y divide-[var(--border)] max-h-[480px] overflow-y-auto">
            {convs.length === 0 ? (
              <p className="px-4 py-6 text-center text-xs text-[var(--text-muted)]">No conversations yet.</p>
            ) : (
              convs.map((c) => (
                <div
                  key={c.id}
                  className={cn(
                    "flex items-center justify-between gap-2 px-3 py-2.5 text-xs hover:bg-[var(--surface-hover)]",
                    activeConvId === c.id ? "bg-[var(--surface-subtle)]" : ""
                  )}
                >
                  <button
                    type="button"
                    className="min-w-0 flex-1 text-left cursor-pointer"
                    onClick={() => loadConv(c.id)}
                  >
                    <p className="truncate font-medium text-[var(--text)]">{c.title}</p>
                    <p className="text-[10px] text-[var(--text-muted)]">
                      {c.purpose} · {c.message_count} msgs
                    </p>
                  </button>
                  <button
                    type="button"
                    aria-label="Delete conversation"
                    onClick={() => delConvMut.mutate(c.id)}
                    className="text-[var(--text-muted)] hover:text-[var(--destructive)] cursor-pointer"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              ))
            )}
          </div>
        </Panel>

        {/* Chat window */}
        <Panel className="lg:col-span-9 flex flex-col min-h-[540px]">
          <PanelHeader>
            <div className="flex items-center gap-2 text-sm font-semibold text-[var(--text)]">
              <Sparkles className="h-4 w-4 text-[var(--accent)]" />
              <span>Cadence LifeOS</span>
            </div>
            {status ? (
              <Badge variant={status.mode === "hybrid_llm" ? "emerald" : "neutral"}>
                {status.mode === "hybrid_llm" ? "Hybrid LLM" : "Deterministic DB mode"}
              </Badge>
            ) : null}
          </PanelHeader>

          <div className="flex-1 overflow-y-auto p-5 space-y-3 max-h-[420px]">
            {messages.length === 0 ? (
              <div className="space-y-4 py-8 text-center">
                <p className="text-xs text-[var(--text-muted)]">
                  Ask about your day, reschedule tasks, record travel, or save preferences. All changes require your approval before saving.
                </p>
                <div className="flex flex-wrap justify-center gap-2">
                  {SUGGESTED.map((p) => (
                    <button
                      key={p}
                      type="button"
                      onClick={() => chatMut.mutate(p)}
                      className="rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] px-3 py-1.5 text-xs text-[var(--text)] hover:border-[var(--border-strong)] cursor-pointer"
                    >
                      {p}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m) => (
                <div
                  key={m.id}
                  className={cn(
                    "group relative max-w-[85%] whitespace-pre-wrap rounded-lg border px-3.5 py-2.5 text-xs leading-relaxed",
                    m.role === "assistant"
                      ? "bg-[var(--surface-subtle)] border-[var(--border)] text-[var(--text)]"
                      : "ml-auto bg-[var(--accent)] border-[var(--accent)] text-white"
                  )}
                >
                  <div>{renderFormattedText(m.content)}</div>
                  {m.role === "assistant" ? (
                    <div className="mt-1.5 flex justify-end opacity-75 transition-opacity sm:opacity-0 sm:group-hover:opacity-100 sm:focus-within:opacity-100">
                      <button
                        type="button"
                        aria-label="Copy assistant reply"
                        onClick={() => {
                          navigator.clipboard?.writeText(m.content).then(
                            () => toast.success("Copied reply."),
                            () => toast.error("Could not copy.")
                          );
                        }}
                        className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] text-[var(--text-muted)] hover:bg-[var(--surface-hover)] hover:text-[var(--text)] cursor-pointer"
                      >
                        <Copy className="h-3 w-3" /> Copy
                      </button>
                    </div>
                  ) : null}
                </div>
              ))
            )}

            {streamingReply !== null ? (
              <div className="max-w-[85%] whitespace-pre-wrap rounded-lg border px-3.5 py-2.5 text-xs leading-relaxed bg-[var(--surface-subtle)] border-[var(--border)] text-[var(--text)]">
                {streamingReply ? renderFormattedText(streamingReply) : "Thinking..."}
              </div>
            ) : null}

            {pendingActions.length > 0 ? (
              <div className="space-y-2 pt-2">
                {pendingActions.map((act) => {
                  const done = Boolean(executedIds[act.action_id]);
                  return (
                    <div
                      key={act.action_id}
                      className="rounded-lg border border-blue-200 dark:border-blue-900/60 bg-[var(--accent-soft)] p-3 flex flex-wrap items-center justify-between gap-3 text-xs"
                    >
                      <div className="min-w-0">
                        <p className="font-semibold text-[var(--text)]">{act.label}</p>
                        <p className="text-[var(--text-secondary)]">{act.description}</p>
                      </div>
                      <Button
                        size="sm"
                        disabled={done || execMut.isPending}
                        onClick={() => execMut.mutate(act)}
                      >
                        {done ? (
                          <>
                            <Check className="h-3.5 w-3.5" /> Approved
                          </>
                        ) : (
                          "Approve & Apply"
                        )}
                      </Button>
                    </div>
                  );
                })}
              </div>
            ) : null}
          </div>

          <form
            className="border-t border-[var(--border)] p-4 flex gap-2 items-end"
            onSubmit={(e) => {
              e.preventDefault();
              if (input.trim()) chatMut.mutate(input.trim());
            }}
          >
            <Textarea
              aria-label="Message AI Assistant"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder='Try "Plan my day", "I prefer mornings", or "Move ML assignment to tomorrow"...'
              className="min-h-[44px] max-h-32 text-xs flex-1"
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  if (input.trim()) chatMut.mutate(input.trim());
                }
              }}
            />
            <VoiceInputButton onTranscript={(t) => setInput((p) => (p ? `${p} ${t}` : t))} />
            <Button type="submit" disabled={!input.trim() || chatMut.isPending}>
              {chatMut.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              <span>Send</span>
            </Button>
          </form>
        </Panel>
      </div>
    </div>
  );
}
