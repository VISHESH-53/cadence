"use client";

import { CheckCircle2, LineChart, Moon, ShieldCheck, Sun } from "lucide-react";
import Link from "next/link";
import { useTheme } from "next-themes";
import React, { useEffect, useState } from "react";
import { BrandMark } from "@/components/ui/primitives";

export function AuthShell({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
}) {
  const { resolvedTheme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  const isDark = mounted && resolvedTheme === "dark";

  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-12 bg-[var(--bg)]">
      {/* Left restrained product context column */}
      <div className="relative hidden lg:flex lg:col-span-5 flex-col justify-between overflow-hidden border-r border-[var(--border)] bg-[var(--sidebar-bg)] p-10">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-28 -left-28 h-80 w-80 rounded-full bg-[var(--accent)] opacity-[0.07] blur-3xl"
        />
        <Link href="/login" className="relative inline-flex items-center gap-2 text-[var(--text)] w-fit">
          <BrandMark className="h-6 w-6" />
          <span className="text-base font-semibold tracking-tight">Cadence</span>
        </Link>

        <div className="relative max-w-sm space-y-6">
          <div className="space-y-2.5">
            <h2 className="text-[28px] font-semibold tracking-[-0.025em] text-[var(--text)] leading-[1.2]">
              Measure commitments with historical precision.
            </h2>
            <p className="text-sm leading-relaxed text-[var(--text-muted)]">
              Organize priorities, record immutable progress entries, track deadlines, and monitor
              real execution trends from a single calm workspace.
            </p>
          </div>
          <ul className="space-y-3.5 text-sm text-[var(--text-secondary)]">
            <li className="flex items-start gap-2.5">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent)]" />
              <span>Append-only progress logs with automatic rollup &amp; undo recalculation</span>
            </li>
            <li className="flex items-start gap-2.5">
              <LineChart className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent)]" />
              <span>Real database-backed analytics, streaks, and period comparisons</span>
            </li>
            <li className="flex items-start gap-2.5">
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent)]" />
              <span>HTTP-only sessions, rotating refresh tokens, CSRF, and strict isolation</span>
            </li>
          </ul>
        </div>

        <div className="relative flex items-center justify-between text-xs text-[var(--text-muted)]">
          <span>Cadence Workspace</span>
          <div className="flex items-center gap-3">
            <Link href="/privacy" className="hover:text-[var(--text)] transition-colors">
              Privacy
            </Link>
            <Link href="/terms" className="hover:text-[var(--text)] transition-colors">
              Terms
            </Link>
          </div>
        </div>
      </div>

      {/* Right auth form column */}
      <div className="relative lg:col-span-7 flex flex-col items-center justify-center px-5 py-10 sm:px-8">
        <div className="absolute top-4 right-4 sm:top-6 sm:right-6">
          <button
            type="button"
            onClick={() => setTheme(isDark ? "light" : "dark")}
            aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
            className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-[var(--border)] bg-[var(--surface)] text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text)] transition-colors cursor-pointer"
          >
            {mounted ? (
              isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />
            ) : (
              <span className="h-4 w-4" />
            )}
          </button>
        </div>

        <div className="w-full max-w-[404px]">
          <div className="mb-8 flex items-center gap-2 lg:hidden">
            <BrandMark className="h-6 w-6 text-[var(--text)]" />
            <span className="text-base font-semibold tracking-tight">Cadence</span>
          </div>

          <div className="mb-6">
            <h1 className="text-[22px] font-semibold tracking-[-0.02em] text-[var(--text)]">{title}</h1>
            <p className="mt-1 text-sm text-[var(--text-muted)]">{subtitle}</p>
          </div>

          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-5 sm:p-6 shadow-[0_1px_2px_rgba(0,0,0,0.04),0_12px_32px_-16px_rgba(0,0,0,0.12)] dark:shadow-[0_1px_0_rgba(255,255,255,0.03)_inset,0_16px_40px_-20px_rgba(0,0,0,0.7)]">
            {children}
          </div>

          {footer ? <div className="mt-5 text-center text-sm text-[var(--text-muted)]">{footer}</div> : null}

          <div className="mt-6 flex items-center justify-center gap-4 text-[11px] text-[var(--text-muted)] lg:hidden">
            <Link href="/privacy" className="hover:text-[var(--text)] transition-colors">
              Privacy Policy
            </Link>
            <span aria-hidden="true">·</span>
            <Link href="/terms" className="hover:text-[var(--text)] transition-colors">
              Terms of Service
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
