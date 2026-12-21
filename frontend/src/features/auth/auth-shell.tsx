"use client";

import Link from "next/link";
import { CheckCircle2, LineChart, ShieldCheck } from "lucide-react";
import React from "react";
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
  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-12 bg-[var(--bg)]">
      {/* Left restrained product context column */}
      <div className="hidden lg:flex lg:col-span-5 flex-col justify-between border-r border-[var(--border)] bg-[var(--sidebar-bg)] p-10">
        <Link href="/login" className="inline-flex items-center gap-2 text-[var(--text)] w-fit">
          <BrandMark className="h-6 w-6" />
          <span className="text-base font-semibold tracking-tight">Cadence</span>
        </Link>

        <div className="max-w-sm space-y-6">
          <div className="space-y-2">
            <h2 className="text-2xl font-semibold tracking-tight text-[var(--text)] leading-snug">
              Measure commitments with historical precision.
            </h2>
            <p className="text-sm leading-relaxed text-[var(--text-muted)]">
              Organize priorities, record immutable progress entries, track deadlines, and monitor
              real execution trends from a single workspace.
            </p>
          </div>
          <ul className="space-y-3 text-sm text-[var(--text-secondary)]">
            <li className="flex items-start gap-2.5">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent)]" />
              <span>Append-only progress logs with automatic rollup & undo recalculation</span>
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

        <p className="text-xs text-[var(--text-muted)]">
          Cadence Workspace · Production Tracker Platform
        </p>
      </div>

      {/* Right auth form column */}
      <div className="lg:col-span-7 flex flex-col items-center justify-center px-5 py-10 sm:px-8">
        <div className="w-full max-w-[400px]">
          <div className="mb-8 flex items-center gap-2 lg:hidden">
            <BrandMark className="h-6 w-6 text-[var(--text)]" />
            <span className="text-base font-semibold tracking-tight">Cadence</span>
          </div>

          <div className="mb-6">
            <h1 className="text-xl font-semibold tracking-tight text-[var(--text)]">{title}</h1>
            <p className="mt-1 text-sm text-[var(--text-muted)]">{subtitle}</p>
          </div>

          <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-6 shadow-[0_1px_3px_rgba(0,0,0,0.03)]">
            {children}
          </div>

          {footer ? <div className="mt-5 text-center text-sm text-[var(--text-muted)]">{footer}</div> : null}
        </div>
      </div>
    </div>
  );
}
