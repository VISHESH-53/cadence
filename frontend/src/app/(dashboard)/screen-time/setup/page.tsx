"use client";

import Link from "next/link";
import React from "react";
import { PageHeader } from "@/components/shared/states";
import { ExtensionSettingsPanel } from "@/features/settings/extension-panel";

export default function ScreenTimeSetupPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Screen Time · Rules & Extension"
        description="Connect the Chrome extension and configure automatic LeetCode, lecture, and website-time rules."
        actions={
          <div className="inline-flex rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] p-0.5 text-xs">
            <Link
              href="/screen-time"
              className="rounded-md px-3 py-1.5 font-medium text-[var(--text-muted)] hover:text-[var(--text)] transition-colors"
            >
              Daily Usage
            </Link>
            <Link
              href="/screen-time/setup"
              className="rounded-md bg-[var(--surface)] px-3 py-1.5 font-medium text-[var(--text)] shadow-sm"
            >
              Rules &amp; Extension
            </Link>
          </div>
        }
      />

      <ExtensionSettingsPanel />
    </div>
  );
}
