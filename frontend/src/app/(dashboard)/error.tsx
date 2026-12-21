"use client";

import { AlertTriangle, RefreshCw } from "lucide-react";
import Link from "next/link";
import React, { useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Panel } from "@/components/ui/primitives";

export default function DashboardError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    // Kept concise; avoids dumping secrets or full state objects.
    console.error("Dashboard route error:", error.message);
  }, [error]);

  return (
    <div className="mx-auto max-w-lg py-16">
      <Panel className="p-6 text-center space-y-4">
        <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-[var(--destructive-soft)] text-[var(--destructive)]">
          <AlertTriangle className="h-5 w-5" />
        </div>
        <div className="space-y-1">
          <h2 className="text-sm font-semibold text-[var(--text)]">Something went wrong loading this page</h2>
          <p className="text-xs text-[var(--text-muted)]">
            {error.message || "An unexpected rendering error occurred. Your saved data is safe."}
          </p>
        </div>
        <div className="flex items-center justify-center gap-2">
          <Button size="sm" onClick={reset}>
            <RefreshCw className="h-3.5 w-3.5" /> Try again
          </Button>
          <Button asChild variant="outline" size="sm">
            <Link href="/dashboard">Back to Overview</Link>
          </Button>
        </div>
      </Panel>
    </div>
  );
}
