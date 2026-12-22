"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, Check, Eye, EyeOff, Loader2 } from "lucide-react";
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
import { cn, evaluatePasswordStrength } from "@/lib/utils";
import { type RegisterFormValues, registerSchema } from "@/lib/validation";
import { authApi } from "@/services/api";

export default function RegisterPage() {
  const router = useRouter();
  const { isAuthenticated, isLoading, setSessionUser } = useAuth();
  const [showPassword, setShowPassword] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      full_name: "",
      email: "",
      password: "",
      confirm_password: "",
      accept_terms: false,
    },
  });

  const passwordValue = watch("password") || "";
  const acceptTerms = watch("accept_terms");
  const strength = evaluatePasswordStrength(passwordValue);

  useEffect(() => {
    if (!isLoading && isAuthenticated) {
      router.replace("/dashboard");
    }
  }, [isAuthenticated, isLoading, router]);

  const onSubmit = async (values: RegisterFormValues) => {
    setServerError(null);
    try {
      const session = await authApi.register(values);
      setSessionUser(session.user);
      toast.success(session.message || "Account created.");
      router.push("/dashboard");
    } catch (err) {
      setServerError(
        err instanceof ApiError ? err.message : "Could not create account. Please try again."
      );
    }
  };

  return (
    <AuthShell
      title="Create your account"
      subtitle="Start tracking goals and progress with real historical analytics."
      footer={
        <>
          Already have an account?{" "}
          <Link href="/login" className="font-medium text-[var(--accent)] hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <div className="space-y-4">
        <GoogleAuthButton
          label="Sign up with Google"
          onSuccess={(session) => {
            setSessionUser(session.user);
            toast.success("Account ready.");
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

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-3.5" noValidate>
          <div className="space-y-1.5">
            <Label htmlFor="reg-name">Full name</Label>
            <Input
              id="reg-name"
              autoComplete="name"
              placeholder="Alex Morgan"
              {...register("full_name")}
            />
            {errors.full_name ? (
              <p className="text-xs text-[var(--destructive)]">{errors.full_name.message}</p>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="reg-email">Email address</Label>
            <Input
              id="reg-email"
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
            <Label htmlFor="reg-password">Password</Label>
            <div className="relative">
              <Input
                id="reg-password"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                placeholder="Create a strong password"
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
            {passwordValue.length > 0 ? (
              <div className="space-y-1.5 pt-1">
                <div className="flex items-center gap-1">
                  {[1, 2, 3, 4, 5].map((idx) => (
                    <div
                      key={idx}
                      className={cn(
                        "h-1 flex-1 rounded-full transition-colors",
                        idx <= strength.score
                          ? strength.score <= 2
                            ? "bg-rose-500"
                            : strength.score <= 4
                            ? "bg-amber-500"
                            : "bg-emerald-500"
                          : "bg-[var(--border)]"
                      )}
                    />
                  ))}
                  <span className="ml-2 text-[11px] text-[var(--text-muted)] tabular-nums">
                    {strength.label}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-1 text-[11px]">
                  {strength.checks.map((c) => (
                    <span
                      key={c.label}
                      className={cn(
                        "flex items-center gap-1",
                        c.met ? "text-emerald-600 dark:text-emerald-400" : "text-[var(--text-muted)]"
                      )}
                    >
                      <Check className={cn("h-3 w-3", c.met ? "opacity-100" : "opacity-30")} />
                      {c.label}
                    </span>
                  ))}
                </div>
              </div>
            ) : (
              <p className="text-[11px] text-[var(--text-muted)]">
                Use 10+ characters with uppercase, lowercase, a number, and a symbol.
              </p>
            )}
            {errors.password ? (
              <p className="text-xs text-[var(--destructive)]">{errors.password.message}</p>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="reg-confirm">Confirm password</Label>
            <Input
              id="reg-confirm"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              placeholder="Re-enter your password"
              {...register("confirm_password")}
            />
            {errors.confirm_password ? (
              <p className="text-xs text-[var(--destructive)]">{errors.confirm_password.message}</p>
            ) : null}
          </div>

          <div className="space-y-1 pt-0.5">
            <div className="flex items-start gap-2">
              <Checkbox
                id="accept-terms"
                checked={acceptTerms}
                onCheckedChange={(checked) => setValue("accept_terms", checked === true)}
                className="mt-0.5"
              />
              <Label
                htmlFor="accept-terms"
                className="text-xs font-normal leading-relaxed text-[var(--text-secondary)] cursor-pointer"
              >
                I agree to the{" "}
                <Link
                  href="/terms"
                  onClick={(e) => e.stopPropagation()}
                  className="font-medium text-[var(--accent)] hover:underline"
                >
                  Terms of Service
                </Link>{" "}
                and{" "}
                <Link
                  href="/privacy"
                  onClick={(e) => e.stopPropagation()}
                  className="font-medium text-[var(--accent)] hover:underline"
                >
                  Privacy Policy
                </Link>
                .
              </Label>
            </div>
            {errors.accept_terms ? (
              <p className="text-xs text-[var(--destructive)]">{errors.accept_terms.message}</p>
            ) : null}
          </div>

          <Button type="submit" className="w-full" disabled={isSubmitting}>
            {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
            <span>{isSubmitting ? "Creating account..." : "Create account"}</span>
          </Button>
        </form>
      </div>
    </AuthShell>
  );
}
