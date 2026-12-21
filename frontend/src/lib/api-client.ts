/**
 * Centralized API client using first-party HTTP-only cookies and double-submit CSRF.
 * Never reads or stores authentication tokens in localStorage or sessionStorage.
 */

export interface ApiErrorDetail {
  field: string;
  issue: string;
}

export class ApiError extends Error {
  status: number;
  code: string;
  details: ApiErrorDetail[];
  requestId?: string;

  constructor(
    message: string,
    status: number,
    code: string = "request_failed",
    details: ApiErrorDetail[] = [],
    requestId?: string
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
  }
}

const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "/api/v1").replace(/\/$/, "");
const CSRF_COOKIE_NAME = "cadence_csrf";

function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = document.cookie.match(new RegExp(`(?:^|;\\s*)${escaped}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

let inFlightRefresh: Promise<boolean> | null = null;
let inFlightCsrf: Promise<string | null> | null = null;

async function ensureCsrfToken(): Promise<string | null> {
  const existing = readCookie(CSRF_COOKIE_NAME);
  if (existing) return existing;
  if (!inFlightCsrf) {
    inFlightCsrf = fetch(`${API_BASE}/auth/csrf`, {
      method: "GET",
      credentials: "include",
      headers: { Accept: "application/json" },
    })
      .then(async (res) => {
        if (!res.ok) return null;
        const data = (await res.json()) as { csrf_token?: string };
        return data.csrf_token || readCookie(CSRF_COOKIE_NAME);
      })
      .catch(() => null)
      .finally(() => {
        inFlightCsrf = null;
      });
  }
  return inFlightCsrf;
}

async function tryRefreshSession(): Promise<boolean> {
  if (!inFlightRefresh) {
    inFlightRefresh = (async () => {
      try {
        const csrf = await ensureCsrfToken();
        const res = await fetch(`${API_BASE}/auth/refresh`, {
          method: "POST",
          credentials: "include",
          headers: {
            Accept: "application/json",
            ...(csrf ? { "X-CSRF-Token": csrf } : {}),
          },
        });
        return res.ok;
      } catch {
        return false;
      } finally {
        inFlightRefresh = null;
      }
    })();
  }
  return inFlightRefresh;
}

export interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  skipAuthRefresh?: boolean;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  const isUnsafe = !["GET", "HEAD", "OPTIONS"].includes(method);
  const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData;

  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");
  if (!isFormData && options.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }
  if (isUnsafe) {
    const csrf = await ensureCsrfToken();
    if (csrf) headers.set("X-CSRF-Token", csrf);
  }

  const doFetch = () =>
    fetch(`${API_BASE}${path}`, {
      ...options,
      method,
      headers,
      credentials: "include",
      body:
        options.body === undefined
          ? undefined
          : isFormData
          ? (options.body as FormData)
          : JSON.stringify(options.body),
    });

  let response = await doFetch();

  // Attempt single-flight refresh once on expired access token
  if (
    response.status === 401 &&
    !options.skipAuthRefresh &&
    !path.startsWith("/auth/login") &&
    !path.startsWith("/auth/register") &&
    !path.startsWith("/auth/refresh") &&
    !path.startsWith("/auth/google")
  ) {
    const clone = response.clone();
    let code = "";
    try {
      const payload = (await clone.json()) as { error?: { code?: string } };
      code = payload.error?.code || "";
    } catch {
      // Ignore parse errors
    }
    if (code === "token_expired" || code === "missing_token") {
      const refreshed = await tryRefreshSession();
      if (refreshed) {
        if (isUnsafe) {
          const freshCsrf = readCookie(CSRF_COOKIE_NAME);
          if (freshCsrf) headers.set("X-CSRF-Token", freshCsrf);
        }
        response = await doFetch();
      }
    }
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let code = "request_failed";
    let details: ApiErrorDetail[] = [];
    let requestId: string | undefined;
    try {
      const payload = (await response.json()) as {
        error?: {
          message?: string;
          code?: string;
          details?: ApiErrorDetail[];
          request_id?: string;
        };
      };
      if (payload.error) {
        message = payload.error.message || message;
        code = payload.error.code || code;
        details = payload.error.details || [];
        requestId = payload.error.request_id;
      }
    } catch {
      // Keep fallback message
    }
    throw new ApiError(message, response.status, code, details, requestId);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}
