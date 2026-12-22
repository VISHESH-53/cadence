"use client";

import { useQuery } from "@tanstack/react-query";
import { useTheme } from "next-themes";
import React, { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/primitives";
import { authApi } from "@/services/api";
import type { AuthSessionResponse } from "@/types/api";

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (cfg: {
            client_id: string;
            callback: (res: { credential?: string }) => void;
          }) => void;
          renderButton: (el: HTMLElement, opts: Record<string, unknown>) => void;
        };
      };
    };
  }
}

const initializedClients = new Set<string>();
const activeHandlers: {
  onSuccess: ((session: AuthSessionResponse) => void) | null;
  onError: ((msg: string) => void) | null;
} = { onSuccess: null, onError: null };

export function GoogleAuthButton({
  onSuccess,
  onError,
  label = "Continue with Google",
}: {
  onSuccess: (session: AuthSessionResponse) => void;
  onError: (msg: string) => void;
  label?: string;
}) {
  const wrapperRef = useRef<HTMLDivElement | null>(null);
  const buttonContainerRef = useRef<HTMLDivElement | null>(null);
  const { resolvedTheme } = useTheme();
  const [containerWidth, setContainerWidth] = useState<number>(0);
  const [gsiReady, setGsiReady] = useState(false);
  const [showConfigNotice, setShowConfigNotice] = useState(false);

  useEffect(() => {
    activeHandlers.onSuccess = onSuccess;
    activeHandlers.onError = onError;
  }, [onSuccess, onError]);

  const { data: providers } = useQuery({
    queryKey: ["auth", "providers"],
    queryFn: authApi.providers,
    staleTime: 300_000,
  });

  // Track the real card width so Google's iframe never overflows narrow mobile screens.
  useEffect(() => {
    const el = wrapperRef.current;
    if (!el) return;
    const measure = () => {
      const w = Math.floor(el.getBoundingClientRect().width);
      if (w > 0) setContainerWidth(Math.min(Math.max(w, 200), 360));
    };
    measure();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, [providers?.google_oauth]);

  useEffect(() => {
    if (!providers?.google_oauth || !providers.google_client_id || containerWidth <= 0) return;

    const gsiTheme = resolvedTheme === "dark" ? "filled_black" : "outline";

    const render = () => {
      if (!window.google?.accounts?.id || !buttonContainerRef.current) return;
      const clientId = providers.google_client_id!;
      if (!initializedClients.has(clientId)) {
        window.google.accounts.id.initialize({
          client_id: clientId,
          callback: async (response) => {
            if (!response.credential) {
              activeHandlers.onError?.("Google did not return an identity token. Please try again.");
              return;
            }
            try {
              const session = await authApi.googleLogin(response.credential, true);
              activeHandlers.onSuccess?.(session);
            } catch (err) {
              activeHandlers.onError?.(err instanceof Error ? err.message : "Google sign-in failed.");
            }
          },
        });
        initializedClients.add(clientId);
      }
      buttonContainerRef.current.innerHTML = "";
      window.google.accounts.id.renderButton(buttonContainerRef.current, {
        theme: gsiTheme,
        size: "large",
        shape: "rectangular",
        width: containerWidth,
        text: "continue_with",
        logo_alignment: "center",
      });
      setGsiReady(true);
    };

    const existing = document.getElementById("google-gsi-script");
    if (existing) {
      if (window.google?.accounts?.id) {
        render();
      } else {
        existing.addEventListener("load", render, { once: true });
      }
      return;
    }

    const script = document.createElement("script");
    script.id = "google-gsi-script";
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = render;
    script.onerror = () => activeHandlers.onError?.("Failed to load Google Identity Services.");
    document.head.appendChild(script);
  }, [providers?.google_oauth, providers?.google_client_id, resolvedTheme, containerWidth]);

  if (providers?.google_oauth && providers.google_client_id) {
    return (
      <div ref={wrapperRef} className="w-full overflow-hidden">
        <div className="relative flex min-h-[42px] w-full items-center justify-center">
          {!gsiReady ? <Skeleton className="h-[40px] w-full rounded-md" /> : null}
          <div
            ref={buttonContainerRef}
            className={gsiReady ? "flex w-full justify-center overflow-hidden" : "sr-only"}
          />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <Button
        type="button"
        variant="outline"
        className="w-full"
        onClick={() => setShowConfigNotice((prev) => !prev)}
      >
        <svg viewBox="0 0 24 24" className="h-4 w-4" aria-hidden="true">
          <path
            fill="#4285F4"
            d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
          />
          <path
            fill="#34A853"
            d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
          />
          <path
            fill="#FBBC05"
            d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
          />
          <path
            fill="#EA4335"
            d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
          />
        </svg>
        <span>{label}</span>
      </Button>
      {showConfigNotice ? (
        <p className="rounded-md border border-[var(--border)] bg-[var(--surface-subtle)] px-3 py-2 text-xs leading-relaxed text-[var(--text-secondary)]">
          Google OAuth 2.0 is implemented on the backend and ready to activate. Configure{" "}
          <code className="font-mono text-[11px]">GOOGLE_CLIENT_ID</code> and{" "}
          <code className="font-mono text-[11px]">NEXT_PUBLIC_GOOGLE_CLIENT_ID</code> to enable
          live sign-in.
        </p>
      ) : null}
    </div>
  );
}
