import Link from "next/link";
import React from "react";
import { BrandMark } from "@/components/ui/primitives";

export const metadata = {
  title: "Terms of Service",
  description: "Terms governing your use of the Cadence productivity platform.",
};

export default function TermsPage() {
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
          <h1 className="text-2xl font-semibold tracking-tight">Terms of Service</h1>
          <p className="text-xs text-[var(--text-muted)]">Effective December 2026</p>
        </div>

        <section className="space-y-3 text-sm leading-relaxed text-[var(--text-secondary)]">
          <h2 className="text-base font-semibold text-[var(--text)]">1. Account Responsibility</h2>
          <p>
            You are responsible for keeping your credentials secure and for activity performed under
            your account. You may revoke active sessions or delete your account at any time in{" "}
            <strong>Settings</strong>.
          </p>
        </section>

        <section className="space-y-3 text-sm leading-relaxed text-[var(--text-secondary)]">
          <h2 className="text-base font-semibold text-[var(--text)]">2. Acceptable Use</h2>
          <p>
            You agree not to attempt to access other users&apos; records, abuse API endpoints, bypass
            rate limits or security controls, or upload unlawful or malicious content.
          </p>
        </section>

        <section className="space-y-3 text-sm leading-relaxed text-[var(--text-secondary)]">
          <h2 className="text-base font-semibold text-[var(--text)]">3. Your Content &amp; AI Output</h2>
          <p>
            You retain ownership of everything you record in Cadence. AI-generated plans and
            suggestions are informational aids — you review and approve changes before they are saved
            to your schedule.
          </p>
        </section>

        <section className="space-y-3 text-sm leading-relaxed text-[var(--text-secondary)]">
          <h2 className="text-base font-semibold text-[var(--text)]">4. Service Availability</h2>
          <p>
            Cadence is provided as-is without warranties of uninterrupted uptime. Please export
            important records periodically if you rely on them for critical commitments.
          </p>
        </section>
      </main>
    </div>
  );
}
