"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import React, { Suspense, useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { AuthShell } from "@/features/auth/auth-shell";
import { ApiError } from "@/lib/api-client";
import { resetPasswordSchema } from "@/lib/validation";
import { authApi } from "@/services/api";

type ResetValues = z.infer<typeof resetPasswordSchema>;

function ResetPasswordInner() {
  const params = useSearchParams();
  const token = params.get("token") || "";
  const [done, setDone] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ResetValues>({
    resolver: zodResolver(resetPasswordSchema),
    defaultValues: { new_password: "", confirm_password: "" },
  });

  if (!token) {
    return (
      <div className="space-y-4">
        <div className="flex items-start gap-2 rounded-md border border-red-200 dark:border-red-900/60 bg-[var(--destructive-soft)] p-3 text-xs text-[var(--destructive)]">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>Reset token is missing. Request a new password reset link.</span>
        </div>
        <Button asChild variant="outline" className="w-full">
          <Link href="/forgot-password">Request reset link</Link>
        </Button>
      </div>
    );
  }

  if (done) {
    return (
      <div className="space-y-4">
        <div className="flex items-start gap-2.5 rounded-md border border-emerald-200 dark:border-emerald-900/60 bg-[var(--success-soft)] p-3 text-xs text-[var(--text)]">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--success)]" />
          <span>Your password has been updated and prior sessions were signed out.</span>
        </div>
        <Button asChild className="w-full">
          <Link href="/login">Continue to sign in</Link>
        </Button>
      </div>
    );
  }

  const onSubmit = async (values: ResetValues) => {
    setServerError(null);
    try {
      await authApi.resetPassword({ token, ...values });
      setDone(true);
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Could not reset password.");
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
      {serverError ? (
        <div className="flex items-start gap-2 rounded-md border border-red-200 dark:border-red-900/60 bg-[var(--destructive-soft)] px-3 py-2 text-xs text-[var(--destructive)]">
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>{serverError}</span>
        </div>
      ) : null}
      <div className="space-y-1.5">
        <Label htmlFor="rp-new">New password</Label>
        <Input id="rp-new" type="password" autoComplete="new-password" {...register("new_password")} />
        {errors.new_password ? (
          <p className="text-xs text-[var(--destructive)]">{errors.new_password.message}</p>
        ) : null}
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="rp-confirm">Confirm new password</Label>
        <Input
          id="rp-confirm"
          type="password"
          autoComplete="new-password"
          {...register("confirm_password")}
        />
        {errors.confirm_password ? (
          <p className="text-xs text-[var(--destructive)]">{errors.confirm_password.message}</p>
        ) : null}
      </div>
      <Button type="submit" className="w-full" disabled={isSubmitting}>
        {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
        <span>{isSubmitting ? "Updating..." : "Update password"}</span>
      </Button>
    </form>
  );
}

export default function ResetPasswordPage() {
  return (
    <AuthShell
      title="Choose a new password"
      subtitle="Use at least 10 characters with uppercase, lowercase, numbers, and symbols."
      footer={
        <Link href="/login" className="font-medium text-[var(--accent)] hover:underline">
          Back to sign in
        </Link>
      }
    >
      <Suspense fallback={<p className="text-sm text-[var(--text-muted)]">Loading...</p>}>
        <ResetPasswordInner />
      </Suspense>
    </AuthShell>
  );
}
