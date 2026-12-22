"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BellRing, Calendar, Download, Link2, Trash2, Upload } from "lucide-react";
import React, { useState } from "react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Chrome, ExternalLink } from "lucide-react";
import Link from "next/link";
import { Panel, PanelHeader } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api-client";

interface ShareLinkItem {
  id: string;
  token: string;
  label: string;
  expires_at: string | null;
  is_active: boolean;
}

export function IntegrationsSettingsPanel() {
  const queryClient = useQueryClient();
  const [shareLabel, setShareLabel] = useState("My Progress Snapshot");
  const [importing, setImporting] = useState(false);

  const { data: gcal } = useQuery({
    queryKey: ["gcal-status"],
    queryFn: () =>
      apiRequest<{ configured: boolean; connected: boolean; last_synced_at: string | null }>(
        "/integrations/google-calendar/status"
      ),
  });

  const { data: vapid } = useQuery({
    queryKey: ["vapid-key"],
    queryFn: () => apiRequest<{ configured: boolean; public_key: string | null }>("/notifications/push/vapid-key"),
  });

  const { data: links = [] } = useQuery({
    queryKey: ["share-links"],
    queryFn: () => apiRequest<ShareLinkItem[]>("/sharing/links"),
  });

  const syncGcalMut = useMutation({
    mutationFn: () => apiRequest<{ imported: number; updated: number }>("/integrations/google-calendar/sync", { method: "POST" }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["gcal-status"] });
      queryClient.invalidateQueries({ queryKey: ["calendar"] });
      toast.success(`Synced Google Calendar: ${res.imported} imported, ${res.updated} updated.`);
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Google Calendar sync failed."),
  });

  const createShareMut = useMutation({
    mutationFn: () =>
      apiRequest<{ id: string; token: string; share_path: string }>("/sharing/links", {
        method: "POST",
        body: { label: shareLabel.trim() || "Progress snapshot", include_goals: true, include_habits: true, include_trackers: true, expires_days: 30 },
      }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["share-links"] });
      const url = `${window.location.origin}${res.share_path}`;
      navigator.clipboard?.writeText(url).catch(() => undefined);
      toast.success("Read-only progress link created & copied!");
    },
  });

  const delShareMut = useMutation({
    mutationFn: (id: string) => apiRequest(`/sharing/links/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["share-links"] });
      toast.success("Share link revoked.");
    },
  });

  const onExportAccount = async () => {
    try {
      const data = await apiRequest<Record<string, unknown>>("/users/me/export");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "cadence-account-export.json";
      a.click();
      URL.revokeObjectURL(url);
      toast.success("Full account data exported.");
    } catch {
      toast.error("Could not export account data.");
    }
  };

  const onImportCsv = async (file: File | undefined) => {
    if (!file) return;
    setImporting(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const csrfMatch = document.cookie.match(/(?:^|;\s*)cadence_csrf=([^;]+)/);
      const headers: Record<string, string> = {};
      if (csrfMatch) headers["X-CSRF-Token"] = decodeURIComponent(csrfMatch[1]);
      const res = await fetch("/api/v1/tasks/import-csv", {
        method: "POST",
        headers,
        credentials: "include",
        body: fd,
      });
      if (!res.ok) throw new Error("CSV import failed.");
      const data = (await res.json()) as { imported: number; skipped: number };
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      toast.success(`Imported ${data.imported} task(s)${data.skipped ? ` (${data.skipped} skipped)` : ""}.`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not import CSV.");
    } finally {
      setImporting(false);
    }
  };

  const onEnablePush = async () => {
    if (typeof window === "undefined" || !("Notification" in window)) {
      toast.info("Browser notifications are not supported on this device.");
      return;
    }
    const perm = await Notification.requestPermission();
    if (perm !== "granted") {
      toast.info("Notification permission was not granted.");
      return;
    }
    if (!vapid?.configured || !vapid.public_key) {
      toast.info("Browser notifications allowed locally. Set VAPID_PUBLIC_KEY & VAPID_PRIVATE_KEY on server for background Web Push.");
      return;
    }
    try {
      const reg = await navigator.serviceWorker.ready;
      const sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: vapid.public_key,
      });
      const json = sub.toJSON();
      await apiRequest("/notifications/push/subscribe", {
        method: "POST",
        body: { endpoint: json.endpoint, p256dh: json.keys?.p256dh, auth: json.keys?.auth },
      });
      toast.success("Background Web Push enabled!");
    } catch {
      toast.error("Could not register Web Push subscription.");
    }
  };

  return (
    <div className="space-y-5">
      {/* Google Calendar Sync */}
      <Panel>
        <PanelHeader>
          <div className="flex items-center gap-2 text-sm font-semibold text-[var(--text)]">
            <Calendar className="h-4 w-4 text-[var(--accent)]" />
            <span>Google Calendar Sync</span>
          </div>
          <Badge variant={gcal?.connected ? "emerald" : "neutral"}>
            {gcal?.connected ? "Connected" : gcal?.configured ? "Ready" : "Needs server secret"}
          </Badge>
        </PanelHeader>
        <div className="p-4 flex flex-wrap items-center justify-between gap-3 text-xs text-[var(--text-secondary)]">
          <span>
            {gcal?.connected
              ? `Synced${gcal.last_synced_at ? ` (${gcal.last_synced_at.slice(0, 16).replace("T", " ")})` : ""}. Pull events so AI Daily Planner never double-books.`
              : gcal?.configured
              ? "Ready to connect Google Calendar with read/write events scope."
              : "Add GOOGLE_CLIENT_SECRET and enable Google Calendar API in Google Cloud to activate 2-way sync."}
          </span>
          {gcal?.connected ? (
            <Button size="sm" variant="outline" onClick={() => syncGcalMut.mutate()} disabled={syncGcalMut.isPending}>
              Sync now
            </Button>
          ) : null}
        </div>
      </Panel>

      {/* Accountability Share Links */}
      <Panel>
        <PanelHeader>
          <div className="flex items-center gap-2 text-sm font-semibold text-[var(--text)]">
            <Link2 className="h-4 w-4 text-[var(--accent)]" />
            <span>Shareable Progress Links</span>
          </div>
        </PanelHeader>
        <div className="p-4 border-b border-[var(--border)] flex flex-wrap gap-2">
          <Input
            value={shareLabel}
            onChange={(e) => setShareLabel(e.target.value)}
            placeholder="Snapshot label"
            className="h-8 text-xs flex-1 min-w-[180px]"
          />
          <Button size="sm" onClick={() => createShareMut.mutate()} disabled={createShareMut.isPending}>
            Create link
          </Button>
        </div>
        <div className="divide-y divide-[var(--border)]">
          {links.length === 0 ? (
            <p className="px-4 py-4 text-xs text-[var(--text-muted)]">
              Create a read-only link showing only goal %, tracker %, and habit streaks (zero private tasks or notes).
            </p>
          ) : (
            links.map((lk) => (
              <div key={lk.id} className="flex items-center justify-between gap-2 px-4 py-2.5 text-xs">
                <div className="min-w-0">
                  <p className="font-medium text-[var(--text)]">{lk.label}</p>
                  <a href={`/share/${lk.token}`} target="_blank" rel="noreferrer" className="font-mono text-[11px] text-[var(--accent)] hover:underline">
                    /share/{lk.token}
                  </a>
                </div>
                <Button variant="ghost" size="iconSm" aria-label="Revoke share link" onClick={() => delShareMut.mutate(lk.id)}>
                  <Trash2 className="h-3.5 w-3.5 text-[var(--destructive)]" />
                </Button>
              </div>
            ))
          )}
        </div>
      </Panel>

      {/* Push, Import CSV & Full Export */}
      <Panel>
        <PanelHeader>
          <h2 className="text-sm font-semibold text-[var(--text)]">Data Portability &amp; Web Push</h2>
        </PanelHeader>
        <div className="p-4 flex flex-wrap items-center gap-2.5 text-xs">
          <Button variant="outline" size="sm" onClick={onEnablePush}>
            <BellRing className="h-3.5 w-3.5" /> Enable Push Alerts
          </Button>
          <Button variant="outline" size="sm" onClick={onExportAccount}>
            <Download className="h-3.5 w-3.5" /> Export All Data (JSON)
          </Button>
          <label className="inline-flex items-center gap-1.5 rounded-md border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs font-medium text-[var(--text)] hover:bg-[var(--surface-hover)] cursor-pointer">
            <Upload className="h-3.5 w-3.5" />
            <span>{importing ? "Importing..." : "Import Tasks (CSV)"}</span>
            <input
              type="file"
              accept=".csv,text/csv"
              className="hidden"
              onChange={(e) => {
                void onImportCsv(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
          </label>
        </div>
      </Panel>

      <Panel>
        <PanelHeader>
          <div className="flex items-center gap-2 text-sm font-semibold text-[var(--text)]">
            <Chrome className="h-4 w-4 text-[var(--accent)]" />
            <span>Browser Extension &amp; Screen Time</span>
          </div>
        </PanelHeader>
        <div className="p-4 flex flex-wrap items-center justify-between gap-3 text-xs text-[var(--text-secondary)]">
          <span>
            Manage sync tokens, daily Digital Wellbeing stats, and LeetCode / lecture auto-completion rules in the dedicated Screen Time section.
          </span>
          <Button asChild size="sm" variant="outline">
            <Link href="/screen-time/setup">
              <ExternalLink className="h-3.5 w-3.5" /> Open Screen Time
            </Link>
          </Button>
        </div>
      </Panel>
    </div>
  );
}
