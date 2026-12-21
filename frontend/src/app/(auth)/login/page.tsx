"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, Eye, EyeOff, Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import React, { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/controls";
import { Input, Label } from "@/components/ui/input";
import { useAuth } from "@/features/auth/auth-context";
import { AuthShell } from "@/features/auth/auth-shell";
import { GoogleAuthButton } from "@/features/auth/google-button";
import { ApiError } from "@/lib/api-client";
import { type LoginFormValues, loginSchema } from "@/lib/validation";
import { authApi } from "@/services/api";

export default function LoginPage() {
  const router = useRouter();
  const { isAuthenticated, isLoading, setSessionUser } = useAuth();
  const [showPassword, setShowPassword] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    setValue,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "", remember_me: false },
  });

  const rememberMe = watch("remember_me");

  useEffect(() => {
    if (!isLoading && isAuthenticated) {
      router.replace("/dashboard");
    }
  }, [isAuthenticated, isLoading, router]);

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    try {
      const session = await authApi.login(values);
      setSessionUser(session.user);
      toast.success("Welcome back.");
      router.push("/dashboard");
    } catch (err) {
      setServerError(
        err instanceof ApiError ? err.message : "Unable to sign in. Please try again."
      );
    }
  };

  return (
    <AuthShell
      title="Sign in to Cadence"
      subtitle="Enter your credentials to access your workspace."
      footer={
        <>
          Don&apos;t have an account?{" "}
          <Link href="/register" className="font-medium text-[var(--accent)] hover:underline">
            Create one
          </Link>
        </>
      }
    >
      <div className="space-y-4">
        <GoogleAuthButton
          onSuccess={(session) => {
            setSessionUser(session.user);
            toast.success("Signed in with Google.");
            router.push("/dashboard");
          }}
          onError={(msg) => setServerError(msg)}
        />

        <div className="relative flex items-center py-1">
          <div className="flex-grow border-t border-[var(--border)]" />
          <span className="mx-3 text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
            or
          </span>
          <div className="flex-grow border-t border-[var(--border)]" />
        </div>

        {serverError ? (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-md border border-red-200 dark:border-red-900/60 bg-[var(--destructive-soft)] px-3 py-2 text-xs text-[var(--destructive)]"
          >
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>{serverError}</span>
          </div>
        ) : null}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          <div className="space-y-1.5">
            <Label htmlFor="login-email">Email address</Label>
            <Input
              id="login-email"
              type="email"
              autoComplete="email"
              placeholder="name@company.com"
              {...register("email")}
            />
            {errors.email ? (
              <p className="text-xs text-[var(--destructive)]">{errors.email.message}</p>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <Label htmlFor="login-password">Password</Label>
              <Link
                href="/forgot-password"
                className="text-xs text-[var(--text-muted)] hover:text-[var(--accent)]"
              >
                Forgot password?
              </Link>
            </div>
            <div className="relative">
              <Input
                id="login-password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                placeholder="Enter your password"
                className="pr-9"
                {...register("password")}
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[var(--text-muted)] hover:text-[var(--text)]"
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            {errors.password ? (
              <p className="text-xs text-[var(--destructive)]">{errors.password.message}</p>
            ) : null}
          </div>

          <div className="flex items-center gap-2">
            <Checkbox
              id="remember-me"
              checked={rememberMe}
              onCheckedChange={(checked) => setValue("remember_me", checked === true)}
            />
            <Label htmlFor="remember-me" className="font-normal text-[var(--text-secondary)] cursor-pointer">
              Keep me signed in for 30 days
            </Label>
          </div>

          <Button type="submit" className="w-full" disabled={isSubmitting}>
            {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
            <span>{isSubmitting ? "Signing in..." : "Sign in"}</span>
          </Button>
        </form>
      </div>
    </AuthShell>
  );
}
