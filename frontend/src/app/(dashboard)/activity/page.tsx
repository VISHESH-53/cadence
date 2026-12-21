"use client";

import { useQuery } from "@tanstack/react-query";
import { Activity, ChevronLeft, ChevronRight } from "lucide-react";
import Link from "next/link";
import React, { useState } from "react";
import { EmptyState, ErrorPanel, PageHeader } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/input";
import { Panel, Skeleton } from "@/components/ui/primitives";
import { useAuth } from "@/features/auth/auth-context";
import { formatDateTime, formatRelative } from "@/lib/utils";
import { insightsApi } from "@/services/api";

export default function ActivityPage() {
  const { user } = useAuth();
  const [page, setPage] = useState(1);
  const [action, setAction] = useState("");

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["activity", page, action],
    queryFn: () => insightsApi.activity({ page, page_size: 25, action: action || undefined }),
  });

  return (
    <div className="space-y-5">
      <PageHeader
        title="Activity"
        description="Chronological audit log of tracker changes, progress updates, and account events."
        actions={
          <SelectField
            aria-label="Filter activity by event type"
            className="h-8 w-auto text-xs"
            value={action}
            onChange={(e) => {
              setAction(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All events</option>
            <option value="tracker.created">Tracker created</option>
            <option value="tracker.updated">Tracker updated</option>
            <option value="tracker.status_changed">Status changed</option>
            <option value="tracker.archived">Archived</option>
            <option value="tracker.deleted">Deleted</option>
            <option value="progress.logged">Progress logged</option>
            <option value="auth.login">Sign in</option>
            <option value="user.password_changed">Password changed</option>
          </SelectField>
        }
      />

      {error ? (
        <ErrorPanel
          message={error instanceof Error ? error.message : "Could not load activity log."}
          onRetry={() => refetch()}
        />
      ) : null}

      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-14 w-full" />
          ))}
        </div>
      ) : !data?.items.length ? (
        <EmptyState
          icon={Activity}
          title="No matching activity"
          description="Events will appear here as you create trackers, log progress, and update account settings."
        />
      ) : (
        <Panel className="overflow-hidden">
          <div className="divide-y divide-[var(--border)]">
            {data.items.map((item) => (
              <div
                key={item.id}
                className="flex flex-col gap-1.5 px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="space-y-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="neutral" className="font-mono text-[10px]">
                      {item.action}
                    </Badge>
                    <span className="text-sm text-[var(--text)]">{item.summary}</span>
                  </div>
                  {item.tracker_id ? (
                    <Link
                      href={`/trackers/${item.tracker_id}`}
                      className="text-xs text-[var(--accent)] hover:underline"
                    >
                      Open tracker
                    </Link>
                  ) : null}
                </div>
                <div className="shrink-0 text-right">
                  <p className="text-xs text-[var(--text-secondary)] tabular-nums">
                    {formatRelative(item.created_at)}
                  </p>
                  <p className="text-[11px] font-mono text-[var(--text-muted)] tabular-nums">
                    {formatDateTime(item.created_at, user?.profile.timezone)}
                  </p>
                </div>
              </div>
            ))}
          </div>

          <div className="flex items-center justify-between border-t border-[var(--border)] px-5 py-2.5 text-xs text-[var(--text-muted)]">
            <span className="tabular-nums">{data.meta.total} events</span>
            <div className="flex items-center gap-1.5">
              <Button
                variant="outline"
                size="sm"
                className="h-7 px-2"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
              >
                <ChevronLeft className="h-3.5 w-3.5" />
              </Button>
              <span className="px-2 tabular-nums">
                {data.meta.page} / {Math.max(1, data.meta.total_pages)}
              </span>
              <Button
                variant="outline"
                size="sm"
                className="h-7 px-2"
                disabled={page >= data.meta.total_pages}
                onClick={() => setPage((p) => p + 1)}
              >
                <ChevronRight className="h-3.5 w-3.5" />
              </Button>
            </div>
          </div>
        </Panel>
      )}
    </div>
  );
}
