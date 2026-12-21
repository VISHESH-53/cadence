"use client";

import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import React, { Suspense, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/auth-context";
import { AuthShell } from "@/features/auth/auth-shell";
import { ApiError } from "@/lib/api-client";
import { authApi } from "@/services/api";

function VerifyEmailInner() {
  const params = useSearchParams();
  const token = params.get("token") || "";
  const { refetchUser } = useAuth();
  const [state, setState] = useState<"loading" | "success" | "error">(token ? "loading" : "error");
  const [message, setMessage] = useState(
    token ? "Verifying your email address..." : "Verification token is missing from this link."
  );

  useEffect(() => {
    if (!token) return;
    let active = true;
    authApi
      .verifyEmail(token)
      .then((res) => {
        if (!active) return;
        setState("success");
        setMessage(res.message);
        void refetchUser();
      })
      .catch((err) => {
        if (!active) return;
        setState("error");
        setMessage(err instanceof ApiError ? err.message : "Verification link is invalid or expired.");
      });
    return () => {
      active = false;
    };
  }, [token, refetchUser]);

  return (
    <div className="space-y-4">
      {state === "loading" ? (
        <div className="flex items-center gap-2.5 text-sm text-[var(--text-secondary)]">
          <Loader2 className="h-4 w-4 animate-spin text-[var(--accent)]" />
          <span>{message}</span>
        </div>
      ) : state === "success" ? (
        <div className="flex items-start gap-2.5 rounded-md border border-emerald-200 dark:border-emerald-900/60 bg-[var(--success-soft)] p-3 text-xs text-[var(--text)]">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--success)]" />
          <span>{message}</span>
        </div>
      ) : (
        <div className="flex items-start gap-2.5 rounded-md border border-red-200 dark:border-red-900/60 bg-[var(--destructive-soft)] p-3 text-xs text-[var(--destructive)]">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{message}</span>
        </div>
      )}

      <Button asChild className="w-full">
        <Link href="/dashboard">Go to workspace</Link>
      </Button>
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <AuthShell
      title="Email verification"
      subtitle="Confirming your Cadence email address."
    >
      <Suspense fallback={<p className="text-sm text-[var(--text-muted)]">Loading...</p>}>
        <VerifyEmailInner />
      </Suspense>
    </AuthShell>
  );
}
