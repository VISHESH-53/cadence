"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  Download,
  Lock,
  MapPin,
  Plus,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { ErrorPanel, PageHeader } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Input, Label, SelectField } from "@/components/ui/input";
import { Panel, PanelHeader, Skeleton } from "@/components/ui/primitives";
import { AIStatusBanner } from "@/features/ai/ai-status-banner";
import { aiApi } from "@/services/ai-api";
import type { MemoryCategory, SavedLocation, TransportMode } from "@/types/ai-lifeos";

const CATEGORIES: { value: MemoryCategory; label: string }[] = [
  { value: "personal_profile", label: "Personal Profile" },
  { value: "long_term_goal", label: "Long-term Goal" },
  { value: "short_term_goal", label: "Short-term Goal" },
  { value: "daily_routine", label: "Daily Routine" },
  { value: "weekly_schedule", label: "Weekly Schedule" },
  { value: "productivity_preference", label: "Productivity Preference" },
  { value: "commitment", label: "Commitment" },
  { value: "travel_preference", label: "Travel Preference" },
  { value: "work_study_preference", label: "Work/Study Preference" },
  { value: "ongoing_project", label: "Ongoing Project" },
  { value: "planning_history", label: "Planning History" },
  { value: "learned_preference", label: "Learned Preference" },
];

export default function AIProfilePage() {
  const queryClient = useQueryClient();
  const { data: profile, isLoading, error, refetch } = useQuery({
    queryKey: ["ai-profile"],
    queryFn: () => aiApi.getProfile(),
  });
  const { data: usage } = useQuery({
    queryKey: ["ai-usage"],
    queryFn: () => aiApi.usage(),
  });

  // Add memory form
  const [memCat, setMemCat] = useState<MemoryCategory>("productivity_preference");
  const [memKey, setMemKey] = useState("");
  const [memVal, setMemVal] = useState("");

  // Add location form
  const [locLabel, setLocLabel] = useState("");
  const [locType, setLocType] = useState<SavedLocation["location_type"]>("home");
  const [locCity, setLocCity] = useState("");
  const [locAddr, setLocAddr] = useState("");
  const [locCommute, setLocCommute] = useState("");
  const [locMode, setLocMode] = useState<TransportMode>("transit");

  // Automation & routine state
  const [wakeTime, setWakeTime] = useState("07:00");
  const [sleepTime, setSleepTime] = useState("22:30");
  const [workHours, setWorkHours] = useState("09:00-17:00");
  const [commuteMin, setCommuteMin] = useState("0");
  const [pomoMin, setPomoMin] = useState("50");
  const [maxProd, setMaxProd] = useState("6");
  const [chronotype, setChronotype] = useState("balanced");
  const [confirmResetOpen, setConfirmResetOpen] = useState(false);

  useEffect(() => {
    if (!profile) return;
    setWakeTime(String(profile.routine?.wake_time || "07:00"));
    setSleepTime(String(profile.routine?.sleep_time || "22:30"));
    setWorkHours(String(profile.routine?.work_hours || "09:00-17:00"));
    setCommuteMin(String(profile.routine?.commute_minutes ?? 0));
    setPomoMin(String(profile.planning_preferences?.pomodoro_minutes || 50));
    setMaxProd(String(profile.planning_preferences?.max_productive_hours || 6));
    setChronotype(String(profile.planning_preferences?.chronotype || "balanced"));
  }, [profile]);

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["ai-profile"] });
    queryClient.invalidateQueries({ queryKey: ["ai-status"] });
  };

  const updateProfileMut = useMutation({
    mutationFn: (body: Record<string, unknown>) => aiApi.updateProfile(body),
    onSuccess: () => {
      invalidate();
      toast.success("AI Profile updated.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not update profile."),
  });

  const addMemMut = useMutation({
    mutationFn: () =>
      aiApi.createMemory({
        category: memCat,
        memory_key: memKey.trim(),
        memory_value: memVal.trim(),
        is_user_confirmed: true,
      }),
    onSuccess: () => {
      setMemKey("");
      setMemVal("");
      invalidate();
      toast.success("Memory saved.");
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not save memory."),
  });

  const confirmMemMut = useMutation({
    mutationFn: (id: string) => aiApi.updateMemory(id, { is_user_confirmed: true }),
    onSuccess: () => {
      invalidate();
      toast.success("Marked as confirmed fact.");
    },
  });

  const delMemMut = useMutation({
    mutationFn: (id: string) => aiApi.deleteMemory(id),
    onSuccess: () => {
      invalidate();
      toast.success("Memory removed.");
    },
  });

  const addLocMut = useMutation({
    mutationFn: () =>
      aiApi.createLocation({
        label: locLabel.trim(),
        location_type: locType,
        city: locCity.trim() || undefined,
        address: locAddr.trim() || undefined,
        default_commute_minutes: locCommute ? Number(locCommute) : null,
        preferred_mode: locMode,
      }),
    onSuccess: () => {
      setLocLabel("");
      setLocCity("");
      setLocAddr("");
      setLocCommute("");
      invalidate();
      toast.success("Location saved (address encrypted at rest).");
    },
  });

  const delLocMut = useMutation({
    mutationFn: (id: string) => aiApi.deleteLocation(id),
    onSuccess: () => {
      invalidate();
      toast.success("Location removed.");
    },
  });

  const resetMut = useMutation({
    mutationFn: () => aiApi.resetMemories(),
    onSuccess: (res) => {
      setConfirmResetOpen(false);
      invalidate();
      toast.success(res.message);
    },
  });

  const onExport = async () => {
    try {
      const data = await aiApi.exportContext();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "cadence-ai-profile.json";
      a.click();
      URL.revokeObjectURL(url);
      toast.success("Personal context exported.");
    } catch {
      toast.error("Could not export context.");
    }
  };

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-9 w-48" />
        <Skeleton className="h-44 w-full" />
      </div>
    );
  }
  if (error || !profile) {
    return (
      <ErrorPanel
        message={error instanceof Error ? error.message : "Could not load AI profile."}
        onRetry={() => refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="My AI Profile"
        description="Inspect, edit, confirm, export, or delete everything Cadence AI knows about you."
        actions={
          <div className="flex flex-wrap gap-2">
            <Button asChild size="sm">
              <Link href="/ai-onboarding">
                <Sparkles className="h-3.5 w-3.5" />
                <span>{profile.onboarding_completed ? "Re-run Onboarding" : "Let AI understand your life"}</span>
              </Link>
            </Button>
            <Button variant="outline" size="sm" onClick={onExport}>
              <Download className="h-3.5 w-3.5" /> Export JSON
            </Button>
          </div>
        }
      />

      <AIStatusBanner status={profile.status} />

      {/* Routine & Productivity Preferences */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Panel className="lg:col-span-7">
          <PanelHeader>
            <h2 className="text-sm font-semibold text-[var(--text)]">Routine &amp; Planning Rules</h2>
            <Button
              size="sm"
              className="h-7 text-xs"
              disabled={updateProfileMut.isPending}
              onClick={() =>
                updateProfileMut.mutate({
                  routine: {
                    wake_time: wakeTime,
                    sleep_time: sleepTime,
                    work_hours: workHours,
                    commute_minutes: Number(commuteMin) || 0,
                  },
                  planning_preferences: {
                    pomodoro_minutes: Number(pomoMin) || 50,
                    max_productive_hours: Number(maxProd) || 6,
                    chronotype,
                  },
                })
              }
            >
              Save rules
            </Button>
          </PanelHeader>
          <div className="p-4 grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
            <div className="space-y-1">
              <Label htmlFor="ap-wake">Wake-up time</Label>
              <Input id="ap-wake" type="time" value={wakeTime} onChange={(e) => setWakeTime(e.target.value)} className="h-8 text-xs" />
            </div>
            <div className="space-y-1">
              <Label htmlFor="ap-sleep">Sleep time</Label>
              <Input id="ap-sleep" type="time" value={sleepTime} onChange={(e) => setSleepTime(e.target.value)} className="h-8 text-xs" />
            </div>
            <div className="space-y-1">
              <Label htmlFor="ap-work">Core work/college</Label>
              <Input id="ap-work" value={workHours} onChange={(e) => setWorkHours(e.target.value)} placeholder="09:00-17:00" className="h-8 text-xs font-mono" />
            </div>
            <div className="space-y-1">
              <Label htmlFor="ap-commute">Commute (min)</Label>
              <Input id="ap-commute" type="number" min={0} max={240} value={commuteMin} onChange={(e) => setCommuteMin(e.target.value)} className="h-8 text-xs" />
            </div>
            <div className="space-y-1">
              <Label htmlFor="ap-pomo">Focus block (min)</Label>
              <Input id="ap-pomo" type="number" min={15} max={120} value={pomoMin} onChange={(e) => setPomoMin(e.target.value)} className="h-8 text-xs" />
            </div>
            <div className="space-y-1">
              <Label htmlFor="ap-max">Max productive hrs</Label>
              <Input id="ap-max" type="number" min={1} max={14} step="0.5" value={maxProd} onChange={(e) => setMaxProd(e.target.value)} className="h-8 text-xs" />
            </div>
            <div className="space-y-1 col-span-2 sm:col-span-3">
              <Label htmlFor="ap-chrono">Energy preference (chronotype)</Label>
              <SelectField id="ap-chrono" value={chronotype} onChange={(e) => setChronotype(e.target.value)} className="h-8 text-xs">
                <option value="morning">Morning person (deep work early)</option>
                <option value="balanced">Balanced</option>
                <option value="night">Night owl (deep work afternoon/evening)</option>
              </SelectField>
            </div>
          </div>
        </Panel>

        {/* Privacy, Automation & Usage */}
        <Panel className="lg:col-span-5">
          <PanelHeader>
            <div className="flex items-center gap-1.5 text-sm font-semibold text-[var(--text)]">
              <ShieldCheck className="h-4 w-4 text-[var(--accent)]" />
              <span>Privacy &amp; Automation</span>
            </div>
          </PanelHeader>
          <div className="p-4 space-y-3 text-xs">
            <label className="flex items-center justify-between cursor-pointer">
              <span className="font-medium text-[var(--text)]">Enable AI LifeOS features</span>
              <input
                type="checkbox"
                checked={profile.ai_enabled}
                onChange={(e) => updateProfileMut.mutate({ ai_enabled: e.target.checked })}
              />
            </label>
            <label className="flex items-center justify-between cursor-pointer">
              <span>Auto morning briefing ({profile.morning_briefing_time})</span>
              <input
                type="checkbox"
                checked={profile.auto_morning_briefing}
                onChange={(e) => updateProfileMut.mutate({ auto_morning_briefing: e.target.checked })}
              />
            </label>
            <label className="flex items-center justify-between cursor-pointer">
              <span>Evening review reminder ({profile.evening_review_time})</span>
              <input
                type="checkbox"
                checked={profile.auto_evening_review}
                onChange={(e) => updateProfileMut.mutate({ auto_evening_review: e.target.checked })}
              />
            </label>
            <label className="flex items-center justify-between cursor-pointer">
              <span>Weekly plan generation (Sunday 18:00)</span>
              <input
                type="checkbox"
                checked={profile.auto_weekly_plan}
                onChange={(e) => updateProfileMut.mutate({ auto_weekly_plan: e.target.checked })}
              />
            </label>
            {usage ? (
              <div className="rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] p-2.5 flex justify-between text-[11px] font-mono tabular-nums">
                <span>Calls: {usage.total_calls}</span>
                <span>Tokens: {usage.total_prompt_tokens + usage.total_completion_tokens}</span>
                <span>Est: ${usage.total_estimated_cost_usd.toFixed(4)}</span>
              </div>
            ) : null}
            <Button
              variant="destructiveOutline"
              size="sm"
              className="w-full"
              disabled={resetMut.isPending}
              onClick={() => setConfirmResetOpen(true)}
            >
              <RotateCcw className="h-3.5 w-3.5" /> Reset AI Memory
            </Button>
          </div>
        </Panel>
      </div>

      {/* Persistent Memories */}
      <Panel>
        <PanelHeader>
          <h2 className="text-sm font-semibold text-[var(--text)]">
            AI Memories ({profile.memories.length})
          </h2>
          <span className="text-[11px] text-[var(--text-muted)]">
            Confirmed facts vs AI-inferred suggestions
          </span>
        </PanelHeader>
        <div className="p-4 border-b border-[var(--border)]">
          <form
            className="grid grid-cols-1 sm:grid-cols-12 gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (memKey.trim() && memVal.trim()) addMemMut.mutate();
            }}
          >
            <SelectField value={memCat} onChange={(e) => setMemCat(e.target.value as MemoryCategory)} className="sm:col-span-3 h-8 text-xs">
              {CATEGORIES.map((c) => (
                <option key={c.value} value={c.value}>{c.label}</option>
              ))}
            </SelectField>
            <Input value={memKey} onChange={(e) => setMemKey(e.target.value)} placeholder="Key (e.g. study_time)" className="sm:col-span-3 h-8 text-xs" />
            <Input value={memVal} onChange={(e) => setMemVal(e.target.value)} placeholder="Value (e.g. Prefer morning DSA)" className="sm:col-span-4 h-8 text-xs" />
            <Button type="submit" size="sm" className="sm:col-span-2 h-8 text-xs" disabled={addMemMut.isPending}>
              <Plus className="h-3.5 w-3.5" /> Add
            </Button>
          </form>
        </div>
        <div className="divide-y divide-[var(--border)]">
          {profile.memories.length === 0 ? (
            <p className="px-5 py-6 text-center text-xs text-[var(--text-muted)]">
              No memories stored yet. Complete onboarding or add your preferences above.
            </p>
          ) : (
            profile.memories.map((m) => (
              <div key={m.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3 text-xs">
                <div className="min-w-0 flex-1 space-y-0.5">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge variant={m.is_user_confirmed ? "emerald" : "amber"}>
                      {m.is_user_confirmed ? "Confirmed" : "AI assumption"}
                    </Badge>
                    <span className="font-mono text-[11px] text-[var(--text-muted)]">
                      {m.category} · {m.memory_key}
                    </span>
                  </div>
                  <p className="text-[var(--text)]">{m.memory_value}</p>
                </div>
                <div className="flex items-center gap-1">
                  {!m.is_user_confirmed ? (
                    <Button variant="outline" size="sm" className="h-7 text-[11px]" onClick={() => confirmMemMut.mutate(m.id)}>
                      <Check className="h-3 w-3" /> Confirm
                    </Button>
                  ) : null}
                  <Button variant="ghost" size="iconSm" aria-label="Delete memory" onClick={() => delMemMut.mutate(m.id)}>
                    <Trash2 className="h-3.5 w-3.5 text-[var(--destructive)]" />
                  </Button>
                </div>
              </div>
            ))
          )}
        </div>
      </Panel>

      {/* Saved Locations */}
      <Panel>
        <PanelHeader>
          <div className="flex items-center gap-1.5 text-sm font-semibold text-[var(--text)]">
            <MapPin className="h-4 w-4 text-[var(--accent)]" />
            <span>Saved Locations</span>
          </div>
          <span className="inline-flex items-center gap-1 text-[11px] text-[var(--text-muted)]">
            <Lock className="h-3 w-3" /> Addresses encrypted at rest (Fernet AES+HMAC)
          </span>
        </PanelHeader>
        <div className="p-4 border-b border-[var(--border)]">
          <form
            className="grid grid-cols-1 sm:grid-cols-12 gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (locLabel.trim()) addLocMut.mutate();
            }}
          >
            <Input value={locLabel} onChange={(e) => setLocLabel(e.target.value)} placeholder="Label (Home, College...)" className="sm:col-span-2 h-8 text-xs" />
            <SelectField value={locType} onChange={(e) => setLocType(e.target.value as SavedLocation["location_type"])} className="sm:col-span-2 h-8 text-xs">
              <option value="home">Home</option>
              <option value="college">College</option>
              <option value="office">Office</option>
              <option value="gym">Gym</option>
              <option value="frequent">Frequent</option>
              <option value="other">Other</option>
            </SelectField>
            <Input value={locCity} onChange={(e) => setLocCity(e.target.value)} placeholder="City" className="sm:col-span-2 h-8 text-xs" />
            <Input value={locAddr} onChange={(e) => setLocAddr(e.target.value)} placeholder="Optional address (encrypted)" className="sm:col-span-3 h-8 text-xs" />
            <Input type="number" value={locCommute} onChange={(e) => setLocCommute(e.target.value)} placeholder="Min" className="sm:col-span-1 h-8 text-xs" />
            <Button type="submit" size="sm" className="sm:col-span-2 h-8 text-xs" disabled={addLocMut.isPending}>
              <Plus className="h-3.5 w-3.5" /> Save
            </Button>
          </form>
        </div>
        <div className="divide-y divide-[var(--border)]">
          {profile.saved_locations.length === 0 ? (
            <p className="px-5 py-5 text-center text-xs text-[var(--text-muted)]">
              No saved locations yet. No GPS tracking is ever performed without explicit permission.
            </p>
          ) : (
            profile.saved_locations.map((loc) => (
              <div key={loc.id} className="flex items-center justify-between gap-3 px-5 py-2.5 text-xs">
                <div className="min-w-0">
                  <span className="font-medium text-[var(--text)]">{loc.label}</span>
                  <span className="ml-2 text-[var(--text-muted)]">
                    {loc.location_type}
                    {loc.city ? ` · ${loc.city}` : ""}
                    {loc.default_commute_minutes ? ` · ${loc.default_commute_minutes}m` : ""}
                    {loc.has_encrypted_address ? " · Encrypted address stored" : ""}
                  </span>
                </div>
                <Button variant="ghost" size="iconSm" aria-label="Delete location" onClick={() => delLocMut.mutate(loc.id)}>
                  <Trash2 className="h-3.5 w-3.5 text-[var(--destructive)]" />
                </Button>
              </div>
            ))
          )}
        </div>
      </Panel>

      <Dialog open={confirmResetOpen} onOpenChange={setConfirmResetOpen}>
        <DialogContent
          title="Reset AI profile & memory?"
          description="This permanently removes all stored AI memories and resets your onboarding summary. Your tasks, trackers, habits, goals, and projects remain safe."
          className="max-w-sm"
        >
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" size="sm" onClick={() => setConfirmResetOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              size="sm"
              disabled={resetMut.isPending}
              onClick={() => resetMut.mutate()}
            >
              {resetMut.isPending ? "Resetting..." : "Yes, reset memory"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
