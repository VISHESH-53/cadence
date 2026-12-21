"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Check, CheckCheck, Trash2 } from "lucide-react";
import Link from "next/link";
import React, { useState } from "react";
import { toast } from "sonner";
import { EmptyState, ErrorPanel, PageHeader } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Panel, Skeleton } from "@/components/ui/primitives";
import { cn, formatRelative } from "@/lib/utils";
import { insightsApi } from "@/services/api";

const TYPE_VARIANT: Record<string, "neutral" | "blue" | "emerald" | "amber" | "rose"> = {
  deadline_reminder: "amber",
  overdue: "rose",
  status_change: "blue",
  completion: "emerald",
  security: "rose",
  system: "neutral",
};

export default function NotificationsPage() {
  const queryClient = useQueryClient();
  const [unreadOnly, setUnreadOnly] = useState(false);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["notifications", "list", unreadOnly],
    queryFn: () => insightsApi.notifications({ page: 1, page_size: 50, unread_only: unreadOnly }),
  });

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["notifications"] });

  const toggleReadMut = useMutation({
    mutationFn: ({ id, is_read }: { id: string; is_read: boolean }) =>
      insightsApi.markNotificationRead(id, is_read),
    onSuccess: () => void refresh(),
  });

  const markAllMut = useMutation({
    mutationFn: () => insightsApi.markAllNotificationsRead(),
    onSuccess: (res) => {
      void refresh();
      toast.success(res.message);
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => insightsApi.deleteNotification(id),
    onSuccess: () => {
      void refresh();
      toast.success("Notification removed.");
    },
  });

  return (
    <div className="space-y-5">
      <PageHeader
        title="Notifications"
        description="Deadline reminders, overdue alerts, completion updates, and security notices."
        actions={
          <div className="flex items-center gap-2">
            <div className="inline-flex rounded-md border border-[var(--border)] bg-[var(--surface)] p-0.5">
              <button
                type="button"
                onClick={() => setUnreadOnly(false)}
                className={cn(
                  "rounded px-2.5 py-1 text-xs font-medium cursor-pointer",
                  !unreadOnly ? "bg-[var(--surface-subtle)] text-[var(--text)]" : "text-[var(--text-muted)]"
                )}
              >
                All
              </button>
              <button
                type="button"
                onClick={() => setUnreadOnly(true)}
                className={cn(
                  "rounded px-2.5 py-1 text-xs font-medium cursor-pointer",
                  unreadOnly ? "bg-[var(--surface-subtle)] text-[var(--text)]" : "text-[var(--text-muted)]"
                )}
              >
                Unread ({data?.unread_count ?? 0})
              </button>
            </div>
            {(data?.unread_count ?? 0) > 0 ? (
              <Button variant="outline" size="sm" onClick={() => markAllMut.mutate()}>
                <CheckCheck className="h-3.5 w-3.5" />
                <span>Mark all read</span>
              </Button>
            ) : null}
          </div>
        }
      />

      {error ? (
        <ErrorPanel
          message={error instanceof Error ? error.message : "Could not load notifications."}
          onRetry={() => refetch()}
        />
      ) : null}

      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-20 w-full" />
          ))}
        </div>
      ) : !data?.items.length ? (
        <EmptyState
          icon={Bell}
          title={unreadOnly ? "No unread notifications" : "No notifications yet"}
          description="You will be alerted here when trackers near deadlines, complete, or security events happen."
        />
      ) : (
        <Panel className="overflow-hidden divide-y divide-[var(--border)]">
          {data.items.map((n) => (
            <div
              key={n.id}
              className={cn(
                "flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-start sm:justify-between",
                !n.is_read ? "bg-[var(--accent-soft)]/35" : ""
              )}
            >
              <div className="space-y-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  {!n.is_read ? (
                    <span className="h-2 w-2 rounded-full bg-[var(--accent)]" aria-label="Unread" />
                  ) : null}
                  <p className="text-sm font-medium text-[var(--text)]">{n.title}</p>
                  <Badge variant={TYPE_VARIANT[n.type] || "neutral"}>
                    {n.type.replace("_", " ")}
                  </Badge>
                  <span className="text-[11px] text-[var(--text-muted)] tabular-nums">
                    {formatRelative(n.created_at)}
                  </span>
                </div>
                <p className="text-xs leading-relaxed text-[var(--text-secondary)]">{n.message}</p>
                {n.tracker_id ? (
                  <Link
                    href={`/trackers/${n.tracker_id}`}
                    className="inline-block pt-0.5 text-xs text-[var(--accent)] hover:underline"
                  >
                    View tracker
                  </Link>
                ) : null}
              </div>

              <div className="flex items-center gap-1.5 shrink-0">
                <Button
                  variant="outline"
                  size="sm"
                  className="h-7 text-xs"
                  onClick={() => toggleReadMut.mutate({ id: n.id, is_read: !n.is_read })}
                >
                  <Check className="h-3 w-3" />
                  <span>{n.is_read ? "Mark unread" : "Mark read"}</span>
                </Button>
                <Button
                  variant="ghost"
                  size="iconSm"
                  aria-label="Delete notification"
                  onClick={() => deleteMut.mutate(n.id)}
                  className="hover:text-[var(--destructive)]"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </div>
            </div>
          ))}
        </Panel>
      )}
    </div>
  );
}
