import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";
import type { TrackerPriority, TrackerStatus } from "@/types/api";
import { PRIORITY_LABELS, STATUS_LABELS } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-[11px] font-medium whitespace-nowrap",
  {
    variants: {
      variant: {
        neutral: "border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--text-secondary)]",
        blue: "border-blue-200 dark:border-blue-900/60 bg-blue-50 dark:bg-blue-950/40 text-blue-700 dark:text-blue-300",
        emerald:
          "border-emerald-200 dark:border-emerald-900/60 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300",
        amber:
          "border-amber-200 dark:border-amber-900/60 bg-amber-50 dark:bg-amber-950/40 text-amber-700 dark:text-amber-300",
        rose: "border-rose-200 dark:border-rose-900/60 bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300",
      },
    },
    defaultVariants: {
      variant: "neutral",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export function StatusBadge({ status }: { status: TrackerStatus }) {
  const map: Record<TrackerStatus, { variant: BadgeProps["variant"]; dot: string }> = {
    not_started: { variant: "neutral", dot: "bg-zinc-400" },
    in_progress: { variant: "blue", dot: "bg-blue-600 dark:bg-blue-400" },
    paused: { variant: "amber", dot: "bg-amber-500 dark:bg-amber-400" },
    completed: { variant: "emerald", dot: "bg-emerald-600 dark:bg-emerald-400" },
    archived: { variant: "neutral", dot: "bg-zinc-300 dark:bg-zinc-600" },
  };
  const cfg = map[status];
  return (
    <Badge variant={cfg.variant}>
      <span className={cn("h-1.5 w-1.5 rounded-full", cfg.dot)} />
      {STATUS_LABELS[status]}
    </Badge>
  );
}

export function PriorityBadge({ priority }: { priority: TrackerPriority }) {
  const map: Record<TrackerPriority, BadgeProps["variant"]> = {
    low: "neutral",
    medium: "neutral",
    high: "amber",
    urgent: "rose",
  };
  return <Badge variant={map[priority]}>{PRIORITY_LABELS[priority]}</Badge>;
}
