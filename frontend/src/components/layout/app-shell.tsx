"use client";

import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import * as Popover from "@radix-ui/react-popover";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  BarChart3,
  Bell,
  Calendar,
  CalendarRange,
  CheckCheck,
  CheckSquare,
  FolderKanban,
  LayoutDashboard,
  ListChecks,
  LogOut,
  MailWarning,
  Menu,
  Monitor,
  Moon,
  Plus,
  Repeat,
  Search,
  Settings,
  Sparkles,
  Sun,
  Target,
  Timer,
  UserCog,
  Wand2,
  WifiOff,
  X,
  Zap,
} from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import React, { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { BrandMark, Skeleton } from "@/components/ui/primitives";
import { useAuth } from "@/features/auth/auth-context";
import { cn, formatRelative, getInitials } from "@/lib/utils";
import { authApi, insightsApi } from "@/services/api";

const CommandPalette = dynamic(
  () => import("@/components/layout/command-palette").then((m) => m.CommandPalette),
  { ssr: false }
);
const QuickAddTaskDialog = dynamic(
  () => import("@/features/tasks/quick-add-dialog").then((m) => m.QuickAddTaskDialog),
  { ssr: false }
);

const NAV_GROUPS = [
  {
    label: "Workspace",
    items: [
      { href: "/my-day", label: "My Day", icon: Sun },
      { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
      { href: "/calendar", label: "Calendar", icon: Calendar },
      { href: "/tasks", label: "Tasks", icon: CheckSquare },
      { href: "/projects", label: "Projects", icon: FolderKanban },
    ],
  },
  {
    label: "Growth",
    items: [
      { href: "/habits", label: "Habits", icon: Repeat },
      { href: "/goals", label: "Goals", icon: Target },
      { href: "/trackers", label: "Trackers", icon: ListChecks },
      { href: "/focus", label: "Focus", icon: Timer },
    ],
  },
  {
    label: "AI LifeOS",
    items: [
      { href: "/ai-setup", label: "1-Prompt Setup", icon: Wand2 },
      { href: "/ai-assistant", label: "AI Assistant", icon: Sparkles },
      { href: "/ai-planner", label: "AI Daily Planner", icon: Calendar },
      { href: "/weekly-planning", label: "Weekly Planning", icon: CalendarRange },
      { href: "/ai-profile", label: "My AI Profile", icon: UserCog },
    ],
  },
  {
    label: "Screen Time",
    items: [
      { href: "/screen-time", label: "Daily Usage", icon: Monitor },
      { href: "/screen-time/setup", label: "Rules & Extension", icon: Zap },
    ],
  },
  {
    label: "Insights",
    items: [
      { href: "/analytics", label: "Analytics", icon: BarChart3 },
      { href: "/activity", label: "Activity", icon: Activity },
      { href: "/notifications", label: "Notifications", icon: Bell },
      { href: "/settings", label: "Settings", icon: Settings },
    ],
  },
] as const;

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, isLoading, isAuthenticated, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const { resolvedTheme, setTheme } = useTheme();
  const queryClient = useQueryClient();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [quickAddOpen, setQuickAddOpen] = useState(false);
  const [paletteMounted, setPaletteMounted] = useState(false);
  const [quickAddMounted, setQuickAddMounted] = useState(false);
  const [mounted, setMounted] = useState(false);
  const [isOffline, setIsOffline] = useState(false);
  const [slowStart, setSlowStart] = useState(false);

  useEffect(() => {
    setMounted(true);
    setIsOffline(!navigator.onLine);
    const goOnline = () => setIsOffline(false);
    const goOffline = () => setIsOffline(true);
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  }, []);

  useEffect(() => {
    if (!isLoading) {
      setSlowStart(false);
      return;
    }
    const timer = window.setTimeout(() => setSlowStart(true), 3500);
    return () => window.clearTimeout(timer);
  }, [isLoading]);

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.replace("/login");
    }
  }, [isLoading, isAuthenticated, router]);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (paletteOpen) setPaletteMounted(true);
  }, [paletteOpen]);

  useEffect(() => {
    if (quickAddOpen) setQuickAddMounted(true);
  }, [quickAddOpen]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const inEditable =
        Boolean(target?.isContentEditable) ||
        ["INPUT", "TEXTAREA", "SELECT"].includes(target?.tagName || "");
      const inDialog = Boolean(document.querySelector('[role="dialog"]'));
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((prev) => !prev);
      } else if (
        e.key.toLowerCase() === "n" &&
        !e.metaKey &&
        !e.ctrlKey &&
        !e.altKey &&
        !inEditable &&
        !inDialog
      ) {
        e.preventDefault();
        setQuickAddOpen(true);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const { data: notifData } = useQuery({
    queryKey: ["notifications", "preview"],
    queryFn: () => insightsApi.notifications({ page: 1, page_size: 6 }),
    enabled: isAuthenticated,
    staleTime: 20_000,
  });

  const markAllRead = useMutation({
    mutationFn: () => insightsApi.markAllNotificationsRead(),
    onMutate: async () => {
      await queryClient.cancelQueries({ queryKey: ["notifications"] });
      const prev = queryClient.getQueryData<{ unread_count?: number; items?: Array<{ is_read?: boolean }> }>([
        "notifications",
        "preview",
      ]);
      if (prev) {
        queryClient.setQueryData(["notifications", "preview"], {
          ...prev,
          unread_count: 0,
          items: prev.items?.map((item) => ({ ...item, is_read: true })) ?? [],
        });
      }
      return { prev };
    },
    onError: (_err, _vars, ctx) => {
      if (ctx?.prev) {
        queryClient.setQueryData(["notifications", "preview"], ctx.prev);
      }
      toast.error("Could not mark notifications as read.");
    },
    onSuccess: () => {
      toast.success("All notifications marked as read.");
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const resendVerify = useMutation({
    mutationFn: () => authApi.resendVerification(user?.email),
    onSuccess: (res) => toast.info(res.message),
    onError: (err) => toast.error(err instanceof Error ? err.message : "Could not send email."),
  });

  if (isLoading || !isAuthenticated || !user) {
    return (
      <div className="min-h-screen flex bg-[var(--bg)]">
        <aside className="hidden lg:block w-[236px] border-r border-[var(--border)] bg-[var(--sidebar-bg)] p-4 space-y-4">
          <Skeleton className="h-6 w-28" />
          <div className="space-y-2 pt-4">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-8 w-full" />
            ))}
          </div>
        </aside>
        <div className="flex-1 p-6 space-y-4">
          <Skeleton className="h-9 w-48" />
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-24 w-full" />
            ))}
          </div>
          {slowStart ? (
            <p className="pt-2 text-xs text-[var(--text-muted)]">
              Waking up the server after idle sleep — first load usually takes about 20 seconds...
            </p>
          ) : null}
        </div>
      </div>
    );
  }

  const unreadCount = notifData?.unread_count ?? 0;

  const renderNavContent = () => (
    <div className="flex h-full flex-col">
      <div className="flex h-14 items-center justify-between border-b border-[var(--border)] px-4">
        <Link href="/my-day" className="flex items-center gap-2 text-[var(--text)]">
          <BrandMark className="h-5 w-5" />
          <span className="text-sm font-semibold tracking-tight">Cadence</span>
        </Link>
        <button
          type="button"
          className="lg:hidden rounded-md p-1 text-[var(--text-muted)] hover:text-[var(--text)]"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation menu"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav aria-label="Primary navigation" className="flex-1 overflow-y-auto space-y-4 px-2.5 py-3">
        {NAV_GROUPS.map((group) => (
          <div key={group.label} className="space-y-0.5">
            <p className="px-2.5 pb-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              {group.label}
            </p>
            {group.items.map(({ href, label, icon: Icon }) => {
              const active =
                pathname === href ||
                (href !== "/dashboard" && href !== "/screen-time" && pathname.startsWith(`${href}/`));
              return (
                <Link
                  key={href}
                  href={href}
                  className={cn(
                    "flex items-center justify-between rounded-md px-2.5 py-1.5 text-[13px] font-medium transition-colors",
                    active
                      ? "bg-[var(--surface)] text-[var(--text)] border border-[var(--border)] shadow-[0_1px_2px_rgba(0,0,0,0.03)]"
                      : "border border-transparent text-[var(--text-secondary)] hover:bg-[var(--surface-hover)] hover:text-[var(--text)]"
                  )}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon
                      className={cn(
                        "h-4 w-4 shrink-0",
                        active ? "text-[var(--accent)]" : "text-[var(--text-muted)]"
                      )}
                    />
                    {label}
                  </span>
                  {href === "/notifications" && unreadCount > 0 ? (
                    <span className="rounded-full bg-[var(--accent)] px-1.5 py-0.5 text-[10px] font-semibold leading-none text-white tabular-nums">
                      {unreadCount > 99 ? "99+" : unreadCount}
                    </span>
                  ) : null}
                </Link>
              );
            })}
          </div>
        ))}
      </nav>

      <div className="border-t border-[var(--border)] p-3">
        <div className="flex items-center gap-2.5 rounded-md px-1.5 py-1">
          {user.profile.avatar_url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={user.profile.avatar_url}
              alt={user.profile.full_name}
              className="h-7 w-7 rounded-full border border-[var(--border)] object-cover"
            />
          ) : (
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[var(--surface-subtle)] border border-[var(--border)] text-[11px] font-medium text-[var(--text)]">
              {getInitials(user.profile.full_name)}
            </div>
          )}
          <div className="min-w-0 flex-1">
            <p className="truncate text-xs font-medium text-[var(--text)]">
              {user.profile.full_name}
            </p>
            <p className="truncate text-[11px] text-[var(--text-muted)]">{user.email}</p>
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <div className={cn("min-h-screen flex bg-[var(--bg)]", user.preferences?.compact_mode ? "compact-ui" : "")}>
      {/* Desktop sidebar */}
      <aside className="hidden lg:block lg:w-[236px] lg:shrink-0 border-r border-[var(--border)] bg-[var(--sidebar-bg)] sticky top-0 h-screen">
        {renderNavContent()}
      </aside>

      {/* Mobile slide-over drawer */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/40"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-[250px] border-r border-[var(--border)] bg-[var(--sidebar-bg)] shadow-xl">
            {renderNavContent()}
          </aside>
        </div>
      ) : null}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--surface)]/95 backdrop-blur px-4 sm:px-6">
          <div className="flex flex-1 items-center gap-2.5 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden inline-flex h-8 w-8 items-center justify-center rounded-md border border-[var(--border)] text-[var(--text-secondary)] hover:bg-[var(--surface-hover)]"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>

            <button
              type="button"
              onClick={() => setPaletteOpen(true)}
              aria-label="Open command palette"
              className="flex h-8 w-full max-w-sm items-center justify-between rounded-md border border-[var(--border)] bg-[var(--bg)] px-2.5 text-xs text-[var(--text-muted)] hover:border-[var(--border-strong)] cursor-pointer"
            >
              <span className="flex items-center gap-2 truncate">
                <Search className="h-3.5 w-3.5 shrink-0" />
                <span className="truncate">Search tasks, events, habits, goals...</span>
              </span>
              <kbd className="hidden rounded border border-[var(--border)] bg-[var(--surface)] px-1 py-0.5 font-mono text-[10px] sm:inline-block">
                ⌘K
              </kbd>
            </button>
          </div>

          <div className="flex items-center gap-1.5">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="hidden sm:inline-flex h-8 text-xs"
              onClick={() => setQuickAddOpen(true)}
            >
              <Plus className="h-3.5 w-3.5" />
              <span>Quick task</span>
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="iconSm"
              onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
              aria-label="Toggle color theme"
            >
              {mounted && resolvedTheme === "dark" ? (
                <Sun className="h-4 w-4" />
              ) : (
                <Moon className="h-4 w-4" />
              )}
            </Button>

            {/* Notifications popover */}
            <Popover.Root>
              <Popover.Trigger asChild>
                <Button
                  type="button"
                  variant="ghost"
                  size="iconSm"
                  className="relative"
                  aria-label="Open notifications"
                >
                  <Bell className="h-4 w-4" />
                  {unreadCount > 0 ? (
                    <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-[var(--accent)] ring-2 ring-[var(--surface)]" />
                  ) : null}
                </Button>
              </Popover.Trigger>
              <Popover.Portal>
                <Popover.Content
                  align="end"
                  sideOffset={8}
                  className="z-50 w-80 rounded-lg border border-[var(--border)] bg-[var(--surface)] shadow-lg focus:outline-none"
                >
                  <div className="flex items-center justify-between border-b border-[var(--border)] px-3.5 py-2.5">
                    <span className="text-xs font-semibold text-[var(--text)]">
                      Notifications {unreadCount > 0 ? `(${unreadCount})` : ""}
                    </span>
                    {unreadCount > 0 ? (
                      <button
                        type="button"
                        onClick={() => markAllRead.mutate()}
                        className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--accent)] hover:underline cursor-pointer"
                      >
                        <CheckCheck className="h-3 w-3" />
                        Mark all read
                      </button>
                    ) : null}
                  </div>
                  <div className="max-h-72 divide-y divide-[var(--border)] overflow-y-auto">
                    {!notifData?.items.length ? (
                      <p className="px-3.5 py-6 text-center text-xs text-[var(--text-muted)]">
                        You&apos;re all caught up.
                      </p>
                    ) : (
                      notifData.items.map((n) => (
                        <div
                          key={n.id}
                          className={cn(
                            "px-3.5 py-2.5 text-xs",
                            !n.is_read ? "bg-[var(--accent-soft)]/50" : ""
                          )}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-medium text-[var(--text)] truncate">{n.title}</span>
                            <span className="shrink-0 text-[10px] text-[var(--text-muted)] tabular-nums">
                              {formatRelative(n.created_at)}
                            </span>
                          </div>
                          <p className="mt-0.5 text-[var(--text-secondary)] line-clamp-2">{n.message}</p>
                        </div>
                      ))
                    )}
                  </div>
                  <div className="border-t border-[var(--border)] p-2">
                    <Button asChild variant="ghost" size="sm" className="w-full">
                      <Link href="/notifications">View all notifications</Link>
                    </Button>
                  </div>
                </Popover.Content>
              </Popover.Portal>
            </Popover.Root>

            {/* Account menu */}
            <DropdownMenu.Root>
              <DropdownMenu.Trigger asChild>
                <button
                  type="button"
                  aria-label="Open account menu"
                  className="ml-1 inline-flex h-8 w-8 items-center justify-center rounded-full border border-[var(--border)] bg-[var(--surface-subtle)] text-xs font-medium text-[var(--text)] hover:border-[var(--border-strong)] cursor-pointer overflow-hidden"
                >
                  {user.profile.avatar_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={user.profile.avatar_url}
                      alt={user.profile.full_name}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    getInitials(user.profile.full_name)
                  )}
                </button>
              </DropdownMenu.Trigger>
              <DropdownMenu.Portal>
                <DropdownMenu.Content
                  align="end"
                  sideOffset={8}
                  className="z-50 min-w-[210px] rounded-lg border border-[var(--border)] bg-[var(--surface)] p-1 shadow-lg"
                >
                  <div className="border-b border-[var(--border)] px-2.5 py-2">
                    <p className="text-xs font-medium text-[var(--text)] truncate">
                      {user.profile.full_name}
                    </p>
                    <p className="text-[11px] text-[var(--text-muted)] truncate">{user.email}</p>
                  </div>
                  <DropdownMenu.Item asChild>
                    <Link
                      href="/settings"
                      className="mt-1 flex cursor-pointer items-center gap-2 rounded-md px-2.5 py-1.5 text-xs text-[var(--text-secondary)] outline-none hover:bg-[var(--surface-hover)] hover:text-[var(--text)]"
                    >
                      <Settings className="h-3.5 w-3.5" />
                      Settings
                    </Link>
                  </DropdownMenu.Item>
                  <DropdownMenu.Separator className="my-1 h-px bg-[var(--border)]" />
                  <DropdownMenu.Item
                    onSelect={() => {
                      void logout().then(() => {
                        toast.success("Signed out.");
                        router.replace("/login");
                      });
                    }}
                    className="flex cursor-pointer items-center gap-2 rounded-md px-2.5 py-1.5 text-xs text-[var(--destructive)] outline-none hover:bg-[var(--destructive-soft)]"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    Sign out
                  </DropdownMenu.Item>
                </DropdownMenu.Content>
              </DropdownMenu.Portal>
            </DropdownMenu.Root>
          </div>
        </header>

        {isOffline ? (
          <div className="flex items-center gap-2 border-b border-red-200 dark:border-red-900/60 bg-[var(--destructive-soft)] px-4 py-2 text-xs text-[var(--text)] sm:px-6" role="status" aria-live="polite">
            <WifiOff className="h-3.5 w-3.5 shrink-0 text-[var(--destructive)]" />
            <span>You appear to be offline. Cached views remain readable; changes require a connection.</span>
          </div>
        ) : null}

        {!user.email_verified ? (
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-amber-200 dark:border-amber-900/60 bg-[var(--warning-soft)] px-4 py-2 text-xs text-[var(--text)] sm:px-6">
            <div className="flex items-center gap-2">
              <MailWarning className="h-3.5 w-3.5 shrink-0 text-[var(--warning)]" />
              <span>
                Your email address (<strong>{user.email}</strong>) is not verified yet. Verify it to
                receive deadline reminder emails.
              </span>
            </div>
            <Button
              variant="outline"
              size="sm"
              disabled={resendVerify.isPending}
              onClick={() => resendVerify.mutate()}
              className="h-7 text-[11px]"
            >
              {resendVerify.isPending ? "Sending..." : "Resend verification"}
            </Button>
          </div>
        ) : null}

        <main className="mx-auto w-full max-w-[1320px] flex-1 px-4 py-6 pb-20 sm:px-6 lg:px-8 lg:pb-6">
          {children}
        </main>
      </div>

      {/* Mobile bottom tab bar for installed-PWA ergonomics */}
      <nav
        aria-label="Mobile quick navigation"
        className="fixed bottom-0 inset-x-0 z-30 flex lg:hidden items-center justify-around border-t border-[var(--border)] bg-[var(--surface)]/95 backdrop-blur py-1.5 px-1"
      >
        {[
          { href: "/my-day", label: "My Day", icon: Sun },
          { href: "/tasks", label: "Tasks", icon: CheckSquare },
          { href: "/ai-setup", label: "AI Setup", icon: Wand2 },
          { href: "/focus", label: "Focus", icon: Timer },
        ].map(({ href, label, icon: Icon }) => {
          const active = pathname === href || pathname.startsWith(`${href}/`);
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                "flex flex-col items-center gap-0.5 rounded-md px-3 py-1 text-[10px] font-medium",
                active ? "text-[var(--accent)]" : "text-[var(--text-muted)]"
              )}
            >
              <Icon className="h-4 w-4" />
              <span>{label}</span>
            </Link>
          );
        })}
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          className="flex flex-col items-center gap-0.5 rounded-md px-3 py-1 text-[10px] font-medium text-[var(--text-muted)] cursor-pointer"
        >
          <Menu className="h-4 w-4" />
          <span>More</span>
        </button>
      </nav>
      {paletteMounted ? (
        <CommandPalette
          open={paletteOpen}
          onOpenChange={setPaletteOpen}
          onQuickAddTask={() => setQuickAddOpen(true)}
        />
      ) : null}
      {quickAddMounted ? (
        <QuickAddTaskDialog open={quickAddOpen} onOpenChange={setQuickAddOpen} />
      ) : null}
    </div>
  );
}
