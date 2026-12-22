import Link from "next/link";
import React from "react";
import { BrandMark } from "@/components/ui/primitives";

export const metadata = {
  title: "Privacy Policy",
  description: "How Cadence collects, secures, and lets you export or delete your data.",
};

export default function PrivacyPage() {
  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
      <header className="border-b border-[var(--border)] bg-[var(--surface)]/95 backdrop-blur sticky top-0 z-10">
        <div className="mx-auto flex h-14 max-w-3xl items-center justify-between px-5 sm:px-8">
          <Link href="/login" className="inline-flex items-center gap-2 font-semibold tracking-tight">
            <BrandMark className="h-5 w-5" />
            <span>Cadence</span>
          </Link>
          <Link href="/login" className="text-xs font-medium text-[var(--accent)] hover:underline">
            Back to sign in
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-3xl px-5 py-12 sm:px-8 space-y-8">
        <div className="space-y-2 border-b border-[var(--border)] pb-6">
          <h1 className="text-2xl font-semibold tracking-tight">Privacy Policy</h1>
          <p className="text-xs text-[var(--text-muted)]">Effective December 2026</p>
        </div>

        <section className="space-y-3 text-sm leading-relaxed text-[var(--text-secondary)]">
          <h2 className="text-base font-semibold text-[var(--text)]">1. Information We Collect</h2>
          <p>
            Cadence stores only the information you provide to run your workspace: your account email,
            display name, optional profile photo, timezone and notification preferences, and the
            trackers, tasks, habits, goals, projects, calendar events, focus sessions, and AI LifeOS
            notes/memories you explicitly enter.
          </p>
        </section>

        <section className="space-y-3 text-sm leading-relaxed text-[var(--text-secondary)]">
          <h2 className="text-base font-semibold text-[var(--text)]">2. Authentication &amp; Security</h2>
          <p>
            Passwords are hashed using Argon2id and never stored in plain text. Sessions use HTTP-only
            cookies with rotating refresh tokens and double-submit CSRF protection — authentication
            tokens are never placed in <code>localStorage</code>. Sensitive saved location references
            are encrypted at rest, and every query is scoped strictly to your authenticated user ID.
          </p>
        </section>

        <section className="space-y-3 text-sm leading-relaxed text-[var(--text-secondary)]">
          <h2 className="text-base font-semibold text-[var(--text)]">3. Optional Third-Party Integrations</h2>
          <p>
            If you choose to sign in with Google, connect Google Calendar, enable web push
            notifications, or use AI planning features when configured by your deployment, only the
            minimum required data for that action is transmitted to the respective provider. Cadence
            does not sell your personal information.
          </p>
        </section>

        <section className="space-y-3 text-sm leading-relaxed text-[var(--text-secondary)]">
          <h2 className="text-base font-semibold text-[var(--text)]">4. Your Controls &amp; Deletion</h2>
          <p>
            You can inspect, edit, or reset AI memories at any time from <strong>My AI Profile</strong>,
            export your workspace data as JSON, and permanently delete your account and associated
            records from <strong>Settings</strong>.
          </p>
        </section>
      </main>
    </div>
  );
}
