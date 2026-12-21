import { clsx, type ClassValue } from "clsx";
import { format, formatDistanceToNow, isValid, parseISO } from "date-fns";
import { twMerge } from "tailwind-merge";
import type { ColorToken, MetricUnit, TrackerPriority, TrackerStatus } from "@/types/api";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatShortDate(value: string | null | undefined): string {
  if (!value) return "—";
  const d = parseISO(value);
  return isValid(d) ? format(d, "MMM d, yyyy") : "—";
}

export function formatDateTime(value: string | null | undefined, timeZone?: string): string {
  if (!value) return "—";
  const d = parseISO(value);
  if (!isValid(d)) return "—";
  if (timeZone) {
    try {
      const parts = new Intl.DateTimeFormat("en-US", {
        timeZone,
        month: "short",
        day: "numeric",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        hourCycle: "h23",
      }).formatToParts(d);
      const get = (t: string) => parts.find((p) => p.type === t)?.value || "";
      return `${get("month")} ${get("day")}, ${get("year")} · ${get("hour")}:${get("minute")}`;
    } catch {
      // fallback to local format below if invalid IANA timezone
    }
  }
  return format(d, "MMM d, yyyy · HH:mm");
}

export function formatRelative(value: string | null | undefined): string {
  if (!value) return "—";
  const d = parseISO(value);
  return isValid(d) ? formatDistanceToNow(d, { addSuffix: true }) : "—";
}

export function formatMetricValue(
  current: number,
  target: number,
  unit: MetricUnit,
  customLabel?: string | null
): string {
  const fmt = (n: number) => (Number.isInteger(n) ? String(n) : n.toFixed(1));
  if (unit === "percent") return `${fmt(current)}% / ${fmt(target)}%`;
  if (unit === "hours") return `${fmt(current)}h / ${fmt(target)}h`;
  if (unit === "boolean") return current >= target ? "Done" : "Pending";
  if (unit === "custom" && customLabel) return `${fmt(current)} / ${fmt(target)} ${customLabel}`;
  return `${fmt(current)} / ${fmt(target)}`;
}

export function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "U";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export const STATUS_LABELS: Record<TrackerStatus, string> = {
  not_started: "Not started",
  in_progress: "In progress",
  paused: "Paused",
  completed: "Completed",
  archived: "Archived",
};

export const PRIORITY_LABELS: Record<TrackerPriority, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  urgent: "Urgent",
};

export const COLOR_DOT_CLASSES: Record<ColorToken, string> = {
  slate: "bg-zinc-400 dark:bg-zinc-500",
  blue: "bg-blue-600 dark:bg-blue-500",
  emerald: "bg-emerald-600 dark:bg-emerald-500",
  amber: "bg-amber-500 dark:bg-amber-400",
  rose: "bg-rose-600 dark:bg-rose-500",
  violet: "bg-violet-600 dark:bg-violet-500",
  cyan: "bg-cyan-600 dark:bg-cyan-500",
  orange: "bg-orange-500 dark:bg-orange-400",
};

export const COLOR_HEX: Record<ColorToken, string> = {
  slate: "#71717a",
  blue: "#2563eb",
  emerald: "#059669",
  amber: "#d97706",
  rose: "#e11d48",
  violet: "#7c3aed",
  cyan: "#0891b2",
  orange: "#ea580c",
};

export function evaluatePasswordStrength(password: string): {
  score: number;
  label: string;
  checks: { label: string; met: boolean }[];
} {
  const checks = [
    { label: "10+ characters", met: password.length >= 10 },
    { label: "Uppercase letter", met: /[A-Z]/.test(password) },
    { label: "Lowercase letter", met: /[a-z]/.test(password) },
    { label: "Number", met: /\d/.test(password) },
    { label: "Special character", met: /[^A-Za-z0-9]/.test(password) },
  ];
  const score = checks.filter((c) => c.met).length;
  const label =
    score === 0 ? "Enter a password" : score <= 2 ? "Weak" : score <= 4 ? "Good" : "Strong";
  return { score, label, checks };
}
