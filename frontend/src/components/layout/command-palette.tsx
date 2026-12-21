"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Calendar,
  CheckSquare,
  FolderKanban,
  LayoutDashboard,
  Plus,
  Repeat,
  Search,
  Settings,
  Sun,
  Target,
  Timer,
  TrendingUp,
} from "lucide-react";
import { useRouter } from "next/navigation";
import React, { useEffect, useRef, useState } from "react";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { cn, COLOR_DOT_CLASSES } from "@/lib/utils";
import { searchApi } from "@/services/productivity-api";

interface QuickAction {
  id: string;
  label: string;
  hint: string;
  icon: React.ComponentType<{ className?: string }>;
  onSelect: () => void;
}

export function CommandPalette({
  open,
  onOpenChange,
  onQuickAddTask,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onQuickAddTask: () => void;
}) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [debounced, setDebounced] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    const t = setTimeout(() => setDebounced(query.trim()), 180);
    return () => clearTimeout(t);
  }, [query]);

  useEffect(() => {
    if (open) {
      setQuery("");
      setDebounced("");
      setActiveIndex(0);
      setTimeout(() => inputRef.current?.focus(), 20);
    }
  }, [open]);

  const { data, isFetching } = useQuery({
    queryKey: ["global-search", debounced],
    queryFn: () => searchApi.search(debounced),
    enabled: open && debounced.length >= 1,
    staleTime: 10_000,
  });

  const go = (href: string) => {
    onOpenChange(false);
    router.push(href);
  };

  const actions: QuickAction[] = [
    {
      id: "new-task",
      label: "Create task",
      hint: "Quick add",
      icon: Plus,
      onSelect: () => {
        onOpenChange(false);
        onQuickAddTask();
      },
    },
    { id: "my-day", label: "Open My Day", hint: "Planner", icon: Sun, onSelect: () => go("/my-day") },
    { id: "cal", label: "Open Calendar", hint: "Schedule", icon: Calendar, onSelect: () => go("/calendar") },
    { id: "focus", label: "Start focus session", hint: "Timer", icon: Timer, onSelect: () => go("/focus") },
    { id: "dash", label: "Open Overview", hint: "Dashboard", icon: LayoutDashboard, onSelect: () => go("/dashboard") },
    { id: "habit", label: "Create habit", hint: "Habits", icon: Repeat, onSelect: () => go("/habits?new=1") },
    { id: "goal", label: "Create goal", hint: "Goals", icon: Target, onSelect: () => go("/goals?new=1") },
    { id: "settings", label: "Navigate to settings", hint: "Account", icon: Settings, onSelect: () => go("/settings") },
  ];

  const filteredActions = debounced
    ? actions.filter((a) => a.label.toLowerCase().includes(debounced.toLowerCase()))
    : actions;

  const searchResults = debounced ? data?.results || [] : [];
  const totalItems = searchResults.length + filteredActions.length;

  useEffect(() => {
    setActiveIndex(0);
  }, [debounced, searchResults.length]);

  const triggerIndex = (idx: number) => {
    if (idx < searchResults.length) {
      go(searchResults[idx].href);
      return;
    }
    const act = filteredActions[idx - searchResults.length];
    if (act) act.onSelect();
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((p) => (totalItems ? (p + 1) % totalItems : 0));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((p) => (totalItems ? (p - 1 + totalItems) % totalItems : 0));
    } else if (e.key === "Enter" && totalItems > 0) {
      e.preventDefault();
      triggerIndex(activeIndex);
    }
  };

  const entityIcon = (t: string) => {
    if (t === "task") return CheckSquare;
    if (t === "project") return FolderKanban;
    if (t === "habit") return Repeat;
    if (t === "goal") return Target;
    if (t === "event") return Calendar;
    return TrendingUp;
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        title="Search & commands"
        description="Search tasks, projects, habits, goals, trackers, and events — or jump straight to an action."
        className="max-w-xl p-0"
      >
        <div className="flex flex-col" onKeyDown={onKeyDown}>
          <div className="flex items-center gap-2 border-b border-[var(--border)] px-3 py-2 rounded-md border bg-[var(--bg)] mb-3">
            <Search className="h-4 w-4 text-[var(--text-muted)]" />
            <input
              ref={inputRef}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search or type a command..."
              aria-label="Global search and command input"
              className="w-full bg-transparent text-sm text-[var(--text)] placeholder:text-[var(--text-muted)] focus:outline-none"
            />
            {isFetching ? <span className="text-[11px] text-[var(--text-muted)]">Searching...</span> : null}
          </div>

          <div className="max-h-80 overflow-y-auto space-y-3">
            {searchResults.length > 0 ? (
              <div>
                <p className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Results
                </p>
                <div className="space-y-0.5">
                  {searchResults.map((item, idx) => {
                    const Icon = entityIcon(item.entity_type);
                    const selected = activeIndex === idx;
                    return (
                      <button
                        key={`${item.entity_type}-${item.id}`}
                        type="button"
                        onMouseEnter={() => setActiveIndex(idx)}
                        onClick={() => triggerIndex(idx)}
                        className={cn(
                          "flex w-full items-center justify-between rounded-md px-2.5 py-2 text-left text-xs cursor-pointer",
                          selected ? "bg-[var(--accent-soft)] text-[var(--text)]" : "hover:bg-[var(--surface-hover)]"
                        )}
                      >
                        <span className="flex items-center gap-2.5 min-w-0">
                          <Icon className="h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
                          <span className="truncate font-medium">{item.title}</span>
                          {item.color ? (
                            <span className={cn("h-1.5 w-1.5 rounded-full shrink-0", COLOR_DOT_CLASSES[item.color])} />
                          ) : null}
                        </span>
                        <span className="shrink-0 text-[11px] text-[var(--text-muted)] ml-2">
                          {item.subtitle}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ) : null}

            {filteredActions.length > 0 ? (
              <div>
                <p className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Commands
                </p>
                <div className="space-y-0.5">
                  {filteredActions.map((act, i) => {
                    const idx = searchResults.length + i;
                    const Icon = act.icon;
                    const selected = activeIndex === idx;
                    return (
                      <button
                        key={act.id}
                        type="button"
                        onMouseEnter={() => setActiveIndex(idx)}
                        onClick={() => triggerIndex(idx)}
                        className={cn(
                          "flex w-full items-center justify-between rounded-md px-2.5 py-2 text-left text-xs cursor-pointer",
                          selected ? "bg-[var(--accent-soft)] text-[var(--text)]" : "hover:bg-[var(--surface-hover)]"
                        )}
                      >
                        <span className="flex items-center gap-2.5">
                          <Icon className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                          <span className="font-medium">{act.label}</span>
                        </span>
                        <span className="text-[11px] text-[var(--text-muted)]">{act.hint}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ) : null}

            {totalItems === 0 && !isFetching ? (
              <p className="py-8 text-center text-xs text-[var(--text-muted)]">
                No matching items or commands found for &ldquo;{debounced}&rdquo;.
              </p>
            ) : null}
          </div>

          <div className="mt-3 flex items-center justify-between border-t border-[var(--border)] pt-2 text-[11px] text-[var(--text-muted)]">
            <span>↑↓ navigate · ↵ open · Esc close</span>
            <span className="font-mono">⌘K / Ctrl+K</span>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
