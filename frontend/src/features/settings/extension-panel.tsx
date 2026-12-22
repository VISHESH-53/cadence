"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Chrome, Copy, KeyRound, Plus, RotateCcw, Trash2, Zap } from "lucide-react";
import React, { useState } from "react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Label, SelectField } from "@/components/ui/input";
import { Panel, PanelHeader } from "@/components/ui/primitives";
import { trackersApi } from "@/services/api";
import {
  type AutomationTargetType,
  type AutomationTriggerType,
  extensionApi,
} from "@/services/extension-api";
import { habitsApi, tasksApi } from "@/services/productivity-api";

const TRIGGER_LABELS: Record<AutomationTriggerType, string> = {
  leetcode_accepted: "LeetCode Accepted",
  video_completed: "Lecture / Video Watched",
  domain_minutes: "Domain Active Time",
};

export function ExtensionSettingsPanel() {
  const queryClient = useQueryClient();
  const [tokenLabel, setTokenLabel] = useState("My Chrome Browser");
  const [newlyCreatedToken, setNewlyCreatedToken] = useState<string | null>(null);

  const [ruleName, setRuleName] = useState("");
  const [triggerType, setTriggerType] = useState<AutomationTriggerType>("leetcode_accepted");
  const [domainFilter, setDomainFilter] = useState("");
  const [keywordFilter, setKeywordFilter] = useState("");
  const [thresholdMinutes, setThresholdMinutes] = useState("0");
  const [targetType, setTargetType] = useState<AutomationTargetType>("habit");
  const [targetId, setTargetId] = useState("");
  const [incrementValue, setIncrementValue] = useState("1");
  const [autoApply, setAutoApply] = useState(true);

  const { data: tokens = [] } = useQuery({
    queryKey: ["extension-tokens"],
    queryFn: extensionApi.listTokens,
  });
  const { data: rules = [] } = useQuery({
    queryKey: ["extension-rules"],
    queryFn: extensionApi.listRules,
  });
  const { data: events = [] } = useQuery({
    queryKey: ["extension-events"],
    queryFn: () => extensionApi.listEvents(12),
  });
  const { data: habits = [] } = useQuery({
    queryKey: ["habits"],
    queryFn: () => habitsApi.list(),
  });
  const { data: tasksData } = useQuery({
    queryKey: ["tasks", "all-for-rules"],
    queryFn: () => tasksApi.list({ view: "all" }),
  });
  const { data: trackersData } = useQuery({
    queryKey: ["trackers", "all-for-rules"],
    queryFn: () => trackersApi.list({ page: 1, page_size: 50 }),
  });

  const targetOptions =
    targetType === "habit"
      ? habits.map((h) => ({ id: h.id, label: h.name }))
      : targetType === "task"
      ? (tasksData?.items || [])
          .filter((t) => t.status !== "done")
          .map((t) => ({ id: t.id, label: t.title }))
      : (trackersData?.items || []).map((t) => ({ id: t.id, label: t.title }));

  const createTokenMut = useMutation({
    mutationFn: () => extensionApi.createToken(tokenLabel.trim() || "Chrome Extension"),
    onSuccess: (res) => {
      setNewlyCreatedToken(res.raw_token);
      queryClient.invalidateQueries({ queryKey: ["extension-tokens"] });
      toast.success("Sync token created — copy it now (shown only once).");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not create token."),
  });

  const revokeTokenMut = useMutation({
    mutationFn: (id: string) => extensionApi.revokeToken(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["extension-tokens"] });
      toast.success("Extension token revoked.");
    },
  });

  const createRuleMut = useMutation({
    mutationFn: () =>
      extensionApi.createRule({
        name: ruleName.trim() || `${TRIGGER_LABELS[triggerType]} rule`,
        trigger_type: triggerType,
        domain_filter: domainFilter.trim() || null,
        keyword_filter: keywordFilter.trim() || null,
        threshold_minutes: Math.max(0, Number(thresholdMinutes) || 0),
        target_type: targetType,
        target_id: targetId,
        increment_value: Math.max(0.01, Number(incrementValue) || 1),
        auto_apply: autoApply,
      }),
    onSuccess: () => {
      setRuleName("");
      setDomainFilter("");
      setKeywordFilter("");
      queryClient.invalidateQueries({ queryKey: ["extension-rules"] });
      toast.success("Automation rule saved.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not create rule."),
  });

  const toggleRuleMut = useMutation({
    mutationFn: ({ id, enabled }: { id: string; enabled: boolean }) =>
      extensionApi.updateRule(id, { enabled }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["extension-rules"] }),
  });

  const deleteRuleMut = useMutation({
    mutationFn: (id: string) => extensionApi.deleteRule(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["extension-rules"] });
      toast.success("Rule deleted.");
    },
  });

  const approveEventMut = useMutation({
    mutationFn: (id: string) => extensionApi.approveEvent(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["extension-events"] });
      queryClient.invalidateQueries({ queryKey: ["screen-time"] });
      queryClient.invalidateQueries({ queryKey: ["habits"] });
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      queryClient.invalidateQueries({ queryKey: ["trackers"] });
      toast.success("Event applied.");
    },
  });

  const undoEventMut = useMutation({
    mutationFn: (id: string) => extensionApi.undoEvent(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["extension-events"] });
      queryClient.invalidateQueries({ queryKey: ["screen-time"] });
      queryClient.invalidateQueries({ queryKey: ["habits"] });
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      queryClient.invalidateQueries({ queryKey: ["trackers"] });
      toast.success("Auto-update undone.");
    },
  });

  return (
    <div className="space-y-5">
      {/* Extension Sync Tokens */}
      <Panel>
        <PanelHeader>
          <div className="flex items-center gap-2 text-sm font-semibold text-[var(--text)]">
            <Chrome className="h-4 w-4 text-[var(--accent)]" />
            <span>Browser Extension &amp; Screen Time Sync</span>
          </div>
          <Badge variant={tokens.some((t) => !t.revoked_at) ? "emerald" : "neutral"}>
            {tokens.filter((t) => !t.revoked_at).length} active token(s)
          </Badge>
        </PanelHeader>
        <div className="p-4 space-y-3 border-b border-[var(--border)]">
          <p className="text-xs text-[var(--text-muted)]">
            Load the <code className="font-mono text-[11px]">extension/</code> folder in Chrome (
            <code className="font-mono text-[11px]">chrome://extensions</code> → Developer mode →
            Load unpacked), then paste a scoped sync token below.
          </p>
          <div className="flex flex-wrap gap-2">
            <Input
              value={tokenLabel}
              onChange={(e) => setTokenLabel(e.target.value)}
              placeholder="Device label (e.g. Laptop Chrome)"
              className="h-8 text-xs flex-1 min-w-[180px]"
            />
            <Button
              size="sm"
              onClick={() => createTokenMut.mutate()}
              disabled={createTokenMut.isPending}
            >
              <KeyRound className="h-3.5 w-3.5" /> Create sync token
            </Button>
          </div>
          {newlyCreatedToken ? (
            <div className="flex items-center justify-between gap-2 rounded-md border border-emerald-200 dark:border-emerald-900/60 bg-[var(--success-soft)] px-3 py-2 text-xs">
              <code className="truncate font-mono text-[11px] text-[var(--text)]">
                {newlyCreatedToken}
              </code>
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  navigator.clipboard?.writeText(newlyCreatedToken).then(
                    () => toast.success("Sync token copied."),
                    () => toast.error("Could not copy token.")
                  );
                }}
              >
                <Copy className="h-3 w-3" /> Copy
              </Button>
            </div>
          ) : null}
        </div>
        <div className="divide-y divide-[var(--border)]">
          {tokens.length === 0 ? (
            <p className="px-4 py-3 text-xs text-[var(--text-muted)]">
              No extension tokens yet. Create one to start syncing active screen time and auto-completions.
            </p>
          ) : (
            tokens.map((t) => (
              <div
                key={t.id}
                className="flex items-center justify-between gap-2 px-4 py-2.5 text-xs"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-[var(--text)]">{t.label}</span>
                    {t.revoked_at ? (
                      <Badge variant="neutral">Revoked</Badge>
                    ) : (
                      <Badge variant="emerald">Active</Badge>
                    )}
                  </div>
                  <p className="font-mono text-[11px] text-[var(--text-muted)]">
                    {t.token_prefix}… ·{" "}
                    {t.last_used_at
                      ? `Last used ${t.last_used_at.slice(0, 16).replace("T", " ")}`
                      : "Never used"}
                  </p>
                </div>
                {!t.revoked_at ? (
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-xs text-[var(--destructive)]"
                    onClick={() => revokeTokenMut.mutate(t.id)}
                  >
                    Revoke
                  </Button>
                ) : null}
              </div>
            ))
          )}
        </div>
      </Panel>

      {/* Automation Rules Builder */}
      <Panel>
        <PanelHeader>
          <div className="flex items-center gap-2 text-sm font-semibold text-[var(--text)]">
            <Zap className="h-4 w-4 text-amber-500" />
            <span>Auto-Completion Rules</span>
          </div>
          <span className="text-[11px] text-[var(--text-muted)]">{rules.length} rule(s)</span>
        </PanelHeader>
        <div className="p-4 border-b border-[var(--border)] grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs">
          <div className="space-y-1">
            <Label htmlFor="rule-name">Rule name</Label>
            <Input
              id="rule-name"
              value={ruleName}
              onChange={(e) => setRuleName(e.target.value)}
              placeholder="e.g. Daily LeetCode"
              className="h-8 text-xs"
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="rule-trigger">Trigger</Label>
            <SelectField
              id="rule-trigger"
              value={triggerType}
              onChange={(e) => {
                const v = e.target.value as AutomationTriggerType;
                setTriggerType(v);
                setThresholdMinutes(v === "domain_minutes" ? "30" : v === "video_completed" ? "10" : "0");
              }}
              className="h-8 text-xs"
            >
              <option value="leetcode_accepted">LeetCode Accepted</option>
              <option value="video_completed">Lecture / Video Watched</option>
              <option value="domain_minutes">Domain Active Minutes</option>
            </SelectField>
          </div>
          <div className="space-y-1">
            <Label htmlFor="rule-target-type">Update target</Label>
            <SelectField
              id="rule-target-type"
              value={targetType}
              onChange={(e) => {
                setTargetType(e.target.value as AutomationTargetType);
                setTargetId("");
              }}
              className="h-8 text-xs"
            >
              <option value="habit">Habit</option>
              <option value="task">Task</option>
              <option value="tracker">Tracker</option>
            </SelectField>
          </div>
          <div className="space-y-1">
            <Label htmlFor="rule-target-id">Specific item</Label>
            <SelectField
              id="rule-target-id"
              value={targetId}
              onChange={(e) => setTargetId(e.target.value)}
              className="h-8 text-xs"
            >
              <option value="">Select {targetType}...</option>
              {targetOptions.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.label}
                </option>
              ))}
            </SelectField>
          </div>
          {triggerType !== "leetcode_accepted" ? (
            <div className="space-y-1">
              <Label htmlFor="rule-domain">Domain filter</Label>
              <Input
                id="rule-domain"
                value={domainFilter}
                onChange={(e) => setDomainFilter(e.target.value)}
                placeholder={triggerType === "video_completed" ? "youtube.com" : "github.com"}
                className="h-8 text-xs"
              />
            </div>
          ) : null}
          {triggerType === "video_completed" ? (
            <div className="space-y-1">
              <Label htmlFor="rule-keywords">Keywords (comma-separated)</Label>
              <Input
                id="rule-keywords"
                value={keywordFilter}
                onChange={(e) => setKeywordFilter(e.target.value)}
                placeholder="lecture, ml, dsa, course"
                className="h-8 text-xs"
              />
            </div>
          ) : null}
          {triggerType !== "leetcode_accepted" ? (
            <div className="space-y-1">
              <Label htmlFor="rule-threshold">Min minutes</Label>
              <Input
                id="rule-threshold"
                type="number"
                min={0}
                value={thresholdMinutes}
                onChange={(e) => setThresholdMinutes(e.target.value)}
                className="h-8 text-xs"
              />
            </div>
          ) : null}
          <div className="space-y-1">
            <Label htmlFor="rule-inc">Increment amount</Label>
            <Input
              id="rule-inc"
              type="number"
              min={0.1}
              step={0.5}
              value={incrementValue}
              onChange={(e) => setIncrementValue(e.target.value)}
              className="h-8 text-xs"
            />
          </div>
          <div className="flex items-end gap-2">
            <label className="flex items-center gap-1.5 text-[11px] text-[var(--text-secondary)] cursor-pointer pb-2">
              <input
                type="checkbox"
                checked={autoApply}
                onChange={(e) => setAutoApply(e.target.checked)}
              />
              Auto-apply (off = ask first)
            </label>
          </div>
          <div className="flex items-end">
            <Button
              size="sm"
              className="w-full"
              disabled={!targetId || createRuleMut.isPending}
              onClick={() => createRuleMut.mutate()}
            >
              <Plus className="h-3.5 w-3.5" /> Add rule
            </Button>
          </div>
        </div>

        <div className="divide-y divide-[var(--border)]">
          {rules.length === 0 ? (
            <p className="px-4 py-3 text-xs text-[var(--text-muted)]">
              Example: trigger <strong>LeetCode Accepted</strong> → auto-complete your{" "}
              <em>&ldquo;1 LeetCode problem a day&rdquo;</em> habit or increment your DSA tracker.
            </p>
          ) : (
            rules.map((r) => (
              <div
                key={r.id}
                className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-medium text-[var(--text)]">{r.name}</span>
                    <Badge variant="blue">{TRIGGER_LABELS[r.trigger_type]}</Badge>
                    <Badge variant={r.auto_apply ? "emerald" : "amber"}>
                      {r.auto_apply ? "Auto" : "Approve first"}
                    </Badge>
                  </div>
                  <p className="text-[11px] text-[var(--text-muted)]">
                    → {r.target_type}: <strong>{r.target_label || "Deleted item"}</strong> (+
                    {r.increment_value})
                    {r.keyword_filter ? ` · keywords: ${r.keyword_filter}` : ""}
                    {r.threshold_minutes > 0 ? ` · ≥${r.threshold_minutes}m` : ""}
                  </p>
                </div>
                <div className="flex items-center gap-1.5">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => toggleRuleMut.mutate({ id: r.id, enabled: !r.enabled })}
                  >
                    {r.enabled ? "Enabled" : "Paused"}
                  </Button>
                  <Button
                    variant="ghost"
                    size="iconSm"
                    aria-label="Delete automation rule"
                    onClick={() => deleteRuleMut.mutate(r.id)}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-[var(--destructive)]" />
                  </Button>
                </div>
              </div>
            ))
          )}
        </div>
      </Panel>

      {/* Recent Auto-Events */}
      {events.length > 0 ? (
        <Panel>
          <PanelHeader>
            <h2 className="text-sm font-semibold text-[var(--text)]">Recent Extension Activity</h2>
          </PanelHeader>
          <div className="divide-y divide-[var(--border)]">
            {events.map((ev) => (
              <div
                key={ev.id}
                className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs"
              >
                <div className="min-w-0">
                  <p className="truncate font-medium text-[var(--text)]">{ev.title}</p>
                  <p className="text-[11px] text-[var(--text-muted)] font-mono">
                    {ev.event_date} · {ev.trigger_type} · {ev.status}
                  </p>
                </div>
                <div className="flex items-center gap-1.5">
                  {ev.status === "pending" ? (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => approveEventMut.mutate(ev.id)}
                    >
                      <Check className="h-3.5 w-3.5" /> Apply
                    </Button>
                  ) : null}
                  {ev.status === "applied" ? (
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => undoEventMut.mutate(ev.id)}
                    >
                      <RotateCcw className="h-3.5 w-3.5" /> Undo
                    </Button>
                  ) : null}
                </div>
              </div>
            ))}
          </div>
        </Panel>
      ) : null}
    </div>
  );
}
