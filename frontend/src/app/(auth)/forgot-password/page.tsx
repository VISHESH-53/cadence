"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { CheckCircle2, Loader2 } from "lucide-react";
import Link from "next/link";
import React, { useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { AuthShell } from "@/features/auth/auth-shell";
import { ApiError } from "@/lib/api-client";
import { forgotPasswordSchema } from "@/lib/validation";
import { authApi } from "@/services/api";

type ForgotValues = z.infer<typeof forgotPasswordSchema>;

export default function ForgotPasswordPage() {
  const [submittedMessage, setSubmittedMessage] = useState<string | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ForgotValues>({
    resolver: zodResolver(forgotPasswordSchema),
    defaultValues: { email: "" },
  });

  const onSubmit = async (values: ForgotValues) => {
    setServerError(null);
    try {
      const res = await authApi.forgotPassword(values.email);
      setSubmittedMessage(res.message);
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Request failed.");
    }
  };

  return (
    <AuthShell
      title="Reset your password"
      subtitle="Enter your email address and we'll send you a reset link."
      footer={
        <Link href="/login" className="font-medium text-[var(--accent)] hover:underline">
          Back to sign in
        </Link>
      }
    >
      {submittedMessage ? (
        <div className="space-y-4">
          <div className="flex items-start gap-2.5 rounded-md border border-emerald-200 dark:border-emerald-900/60 bg-[var(--success-soft)] p-3 text-sm text-[var(--text)]">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--success)]" />
            <p className="text-xs leading-relaxed">{submittedMessage}</p>
          </div>
          <Button variant="outline" className="w-full" onClick={() => setSubmittedMessage(null)}>
            Try another email
          </Button>
        </div>
      ) : (
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          {serverError ? (
            <p className="rounded-md border border-red-200 dark:border-red-900/60 bg-[var(--destructive-soft)] px-3 py-2 text-xs text-[var(--destructive)]">
              {serverError}
            </p>
          ) : null}
          <div className="space-y-1.5">
            <Label htmlFor="fp-email">Email address</Label>
            <Input
              id="fp-email"
              type="email"
              autoComplete="email"
              placeholder="name@company.com"
              {...register("email")}
            />
            {errors.email ? (
              <p className="text-xs text-[var(--destructive)]">{errors.email.message}</p>
            ) : null}
          </div>
          <Button type="submit" className="w-full" disabled={isSubmitting}>
            {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
            <span>{isSubmitting ? "Sending..." : "Send reset link"}</span>
          </Button>
        </form>
      )}
    </AuthShell>
  );
}
