# Architecture & Engineering Design Document — Cadence

**Product:** Cadence — Production-Grade SaaS Tracker Platform  
**Architecture Style:** Modular Monolith (scalable, single deployable API + Next.js frontend + Celery worker)  
**Version:** 1.0.0

---

## 1. Executive Summary & Design Goals

Cadence is a multi-tenant personal and professional progress tracker SaaS designed for durability, strict tenant/user isolation, verifiable historical analytics, and high-trust authentication.

Key architectural principles:

1. **Modular Monolith First:** Clean domain boundaries inside a single FastAPI service and a single Next.js App Router frontend. No premature microservices.
2. **Database as Source of Truth:** All dashboard counters, trends, comparisons, streaks, and activity timelines are derived strictly from relational PostgreSQL records. Zero hardcoded metrics, zero `localStorage` persistence for domain data or credentials.
3. **Immutable Historical Progress:** Progress updates append rows to `progress_entries`; tracker summary fields (`current_value`, `progress_pct`, `status`, `completed_at`) are atomically recalculated inside the same database transaction.
4. **Defense-in-Depth Security:** Argon2id password hashing, HTTP-only JWT access tokens, rotating hashed refresh tokens with family reuse detection, double-submit CSRF protection, strict backend ownership enforcement on every query, rate limiting, account lockout, and explicit security headers.
5. **Graceful External Dependency Boundaries:** Real integrations for Google OAuth 2.0, SMTP email, PostgreSQL, and Redis. When optional credentials (Google OAuth, SMTP) are omitted in local development, the app explicitly flags them as unconfigured rather than faking success.

---

## 2. System Context Diagram

```mermaid
flowchart LR
    User["User Browser (Desktop / Tablet / Mobile)"]
    FE["Next.js App Router\n(TypeScript, Tailwind, TanStack Query)"]
    API["FastAPI Backend\n(/api/v1 Modular Monolith)"]
    PG[("PostgreSQL 16\n(Primary Relational DB)")]
    Redis[("Redis 7\n(Cache, Rate Limit, Broker)")]
    Worker["Celery Worker & Beat\n(Reminders, Email, Cleanup)"]
    Google["Google OAuth 2.0 / JWKS"]
    SMTP["SMTP Provider\n(Resend / Postmark / SES)"]

    User -->|"HTTPS + Cookies + X-CSRF-Token"| FE
    FE -->|"Same-origin /api/v1 proxy or CORS"| API
    API -->|"SQLAlchemy 2.0 (Pooled)"| PG
    API -->|"Cache / Rate Limits / Enqueue"| Redis
    API -->|"Verify ID Token / Auth Code"| Google
    Worker -->|"Consume Tasks"| Redis
    Worker -->|"Read/Write Reminders & Cleanup"| PG
    Worker -->|"Send Verification / Reset / Alerts"| SMTP
```

---

## 3. Repository Structure

```text
Tracker/
├── frontend/
│   ├── src/
│   │   ├── app/                    # Next.js App Router routes (public auth + protected app)
│   │   │   ├── (auth)/             # login, register, forgot-password, reset-password, verify-email
│   │   │   ├── (dashboard)/        # overview, trackers, trackers/[id], analytics, activity, notifications, settings
│   │   │   ├── layout.tsx
│   │   │   └── globals.css
│   │   ├── components/
│   │   │   ├── ui/                 # Reusable accessible UI primitives (shadcn/ui conventions)
│   │   │   ├── layout/             # Sidebar, Topbar, MobileNav, CommandSearch, ThemeToggle
│   │   │   └── shared/             # EmptyState, ErrorBoundary, ConfirmDialog, LoadingSkeleton
│   │   ├── features/               # Domain modules (auth, dashboard, trackers, analytics, activity, notifications, settings)
│   │   ├── hooks/                  # Shared React hooks (debounce, media query, keyboard shortcuts)
│   │   ├── lib/                    # API client (CSRF + refresh interceptor), utils, validation schemas, query client
│   │   ├── services/               # Typed API service functions per domain
│   │   ├── types/                  # Strict TypeScript interfaces mirroring Pydantic schemas
│   │   └── styles/                 # Additional design tokens if needed
│   ├── public/
│   ├── tests/                      # Vitest unit/component tests + Playwright E2E tests
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py             # FastAPI DI (DB session, current user, CSRF, rate limits, services)
│   │   │   └── v1/                 # Versioned REST routers (auth, users, categories, tags, trackers, progress, dashboard, analytics, activity, notifications, health)
│   │   ├── core/                   # Settings, security (Argon2id/JWT/CSRF/tokens), logging, exceptions, redis client, email
│   │   ├── models/                 # SQLAlchemy 2.0 ORM models (13 normalized tables)
│   │   ├── schemas/                # Pydantic v2 request/response DTOs (never expose ORM models directly)
│   │   ├── repositories/           # Data access layer enforcing user_id scoping on every query
│   │   ├── services/               # Business logic, transactions, ownership guards, cache invalidation
│   │   ├── middleware/             # Request ID, structured logging, security headers, CORS
│   │   ├── workers/                # Celery app, Beat schedule, deadline reminders, email dispatch, cleanup tasks
│   │   └── main.py                 # App factory, lifespan, OpenAPI metadata, exception handlers
│   ├── migrations/                 # Alembic version-controlled schema migrations
│   ├── tests/                      # Pytest suite (unit, integration, auth, security, isolation, migrations)
│   ├── requirements.txt
│   └── requirements-dev.txt
├── infrastructure/
│   ├── docker/                     # Production multi-stage Dockerfiles + Nginx/Caddy notes
│   └── deployment/                 # Production deployment guide (Vercel + Cloud Run/ECS + Managed PG/Redis)
├── .github/workflows/              # CI pipeline (lint, typecheck, backend pytest w/ PG+Redis, frontend vitest, Playwright E2E, docker build)
├── docs/                           # Architecture, ERD, API Contracts, Security, Checklist
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

---

## 4. Layering & Separation of Concerns

### Backend Layers
1. **Middleware:** Request ID correlation, structured JSON logs, security headers, CORS.
2. **Router (`api/v1/`):** HTTP parsing, query parameter constraints, status codes, cookie setting, OpenAPI documentation. Zero direct SQL.
3. **Dependencies (`api/deps.py`):** Per-request DB session lifecycle, authenticated user resolution, CSRF verification, rate-limit checks, service wiring.
4. **Services (`services/`):** Transactional business rules, state transitions, progress recalculation, activity logging, notification creation, cache invalidation.
5. **Repositories (`repositories/`):** Parameterized SQLAlchemy 2.0 queries with mandatory `user_id` ownership predicate and eager loading (`selectinload` / `joinedload`) to eliminate N+1 queries.
6. **Models (`models/`):** Relational schema, constraints, indexes, foreign keys, cascades.
7. **Schemas (`schemas/`):** Explicit Pydantic input validation and output serialization (strips `password_hash`, token hashes, internal fields).

### Frontend Layers
1. **Presentation (`components/ui`, `components/layout`):** Accessible, theme-aware UI primitives with restrained visual hierarchy.
2. **Domain Features (`features/<domain>`):** Cohesive tables, forms, dialogs, charts, and empty/error states.
3. **Server State (`hooks` + TanStack Query):** Caching, background refetch, mutation invalidation, error propagation.
4. **API Layer (`lib/api-client.ts`, `services/`):** Centralized fetch wrapper with `credentials: "include"`, automatic `X-CSRF-Token` attachment, single-flight silent refresh on `401`, and typed error normalization.

---

## 5. Authentication & Session Architecture

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI (/api/v1/auth)
    participant DB as PostgreSQL
    participant G as Google OAuth

    Note over B,A: Email/Password Login
    B->>A: GET /auth/csrf
    A-->>B: Set-Cookie csrf_token (non-HttpOnly) + JSON token
    B->>A: POST /auth/login (email, password, remember_me) + X-CSRF-Token
    A->>DB: Lookup user + check lock status
    A->>A: Verify Argon2id hash (dummy hash if user missing)
    A->>DB: Create user_sessions row (family_id, hashed refresh token)
    A-->>B: Set-Cookie access_token (HttpOnly, short TTL) + refresh_token (HttpOnly, scoped)

    Note over B,A: Token Refresh Rotation & Reuse Detection
    B->>A: POST /auth/refresh (Cookie: refresh_token) + X-CSRF-Token
    A->>DB: Lookup by SHA-256(refresh_token)
    alt Token matches previous_token_hash (REUSE!)
        A->>DB: Revoke ENTIRE session family
        A-->>B: 401 Unauthorized (clear cookies)
    else Active valid token
        A->>DB: Rotate token hash, store old as previous_token_hash
        A-->>B: New access_token + refresh_token cookies
    end

    Note over B,G: Google OAuth 2.0 Login
    B->>G: Google Identity Services / OAuth Redirect (state + nonce)
    G-->>B: Signed ID Token (credential) or Auth Code
    B->>A: POST /auth/google (id_token OR code + state) + X-CSRF-Token
    A->>G: Cryptographically verify signature, aud, iss, exp, email_verified
    A->>DB: Find by google_sub (or link verified email) / Create user + profile + defaults
    A-->>B: Set-Cookie access_token + refresh_token + csrf_token
```

### Cookie & Token Policy
| Artifact | Storage | HttpOnly | SameSite | Path | Default TTL |
|---|---|---|---|---|---|
| `cadence_access` | Cookie | Yes | Lax | `/` | 15 min |
| `cadence_refresh` | Cookie | Yes | Lax | `/api/v1/auth` | 7 days (30 days w/ Remember Me) |
| `cadence_csrf` | Cookie | No (double-submit) | Lax | `/` | 7 days (30 days w/ Remember Me) |
| DB refresh token | PostgreSQL | SHA-256 hash only | — | — | Matches cookie |
| Email verify token | PostgreSQL | SHA-256 hash only | — | — | 24 hours |
| Password reset token | PostgreSQL | SHA-256 hash only | — | — | 1 hour |

- `Secure=True` automatically enforced whenever `COOKIE_SECURE=true` (mandatory in `production`).
- Frontend **never** stores auth tokens, session IDs, or passwords in `localStorage` or `sessionStorage`.
- CSRF protection checks `X-CSRF-Token` header === `cadence_csrf` cookie (`hmac.compare_digest`) AND validates `Origin` against allowed origins on unsafe HTTP methods (`POST`, `PUT`, `PATCH`, `DELETE`) when cookie auth is present (excluding safe initial entrypoints `/auth/login`, `/auth/register`, `/auth/forgot-password`, `/auth/reset-password`, `/auth/verify-email` which still enforce Origin check). Actually, our frontend always fetches `/auth/csrf` first and attaches `X-CSRF-Token` even on login/register/reset to eliminate login-CSRF too!

---

## 6. Key Architecture Decision Records (ADRs)

| ADR | Decision | Rationale |
|---|---|---|
| ADR-001 | Modular monolith (FastAPI + Next.js + Celery) | Lower operational overhead, transactional consistency, easy extraction later. |
| ADR-002 | Synchronous SQLAlchemy 2.0 + `psycopg[binary]` v3 | Mature pooling, straightforward Alembic migrations, clean pytest transaction fixtures, excellent Python 3.14 compatibility. |
| ADR-003 | Same-origin Next.js rewrite proxy (`/api/v1/*` -> backend) in dev & optional in prod | Keeps HTTP-only cookies strictly first-party (`SameSite=Lax`), avoiding brittle cross-domain cookie issues while still configuring strict CORS for direct API deployments. |
| ADR-004 | Immutable `progress_entries` + transactional rollup on `trackers` | Fast dashboard reads without scanning all history while keeping 100% accurate historical auditability and undo/delete recalculation. |
| ADR-005 | Argon2id (`argon2-cffi`) for password hashing | OWASP #1 recommended memory-hard algorithm resistant to GPU/ASIC brute-force. |
| ADR-006 | Refresh token rotation with family reuse detection | Detects stolen refresh token replay immediately and terminates compromised sessions. |
| ADR-007 | Dialect-safe column types (`Uuid`, `DateTime(timezone=True)`, `JSONB().with_variant(JSON(), "sqlite")`, `Numeric`) | Production PostgreSQL gets native UUID/TIMESTAMPTZ/JSONB/NUMERIC; local fallback tests work cleanly without altering model definitions. |
| ADR-008 | Soft-delete on `trackers` and `users` (`deleted_at`) + hard delete endpoint for GDPR/account purge | Prevents accidental data loss while enabling full account erasure when requested. |

---

## 7. Design System Overview

- **Brand:** Cadence
- **Aesthetic:** Minimal, quiet precision inspired by Linear, Stripe Dashboard, Vercel, and Height. No glassmorphism, no emoji nav, no gratuitous gradients, no oversized hero banners inside the app.
- **Color Palette (Semantic CSS Variables):**
  - Light canvas `#FAFAFA` / surface `#FFFFFF` / subtle `#F4F4F5` / border `#E4E4E7` / primary text `#09090B` / muted text `#71717A`.
  - Dark canvas `#09090B` / surface `#111113` / subtle `#18181B` / border `#27272A` / primary text `#FAFAFA` / muted text `#A1A1AA`.
  - Primary Accent: Crisp Cobalt `#2563EB` (dark `#3B82F6`), restrained for CTAs, active indicators, and primary chart series.
  - Status Tokens: Slate (`not_started`), Cobalt (`in_progress`), Amber (`paused`), Emerald (`completed`), Rose (`overdue` / `urgent` / destructive).
- **Typography:** `Inter` UI font, `JetBrains Mono` with `tabular-nums` for counts, percentages, timestamps, and charts.
- **Spacing & Geometry:** 4px baseline grid, `6px`–`8px` border radii, `1px` crisp hairline borders, minimal drop shadows reserved for popovers/dialogs.
- **Charts (Recharts):** Restrained strokes, muted gridlines, clean tooltips, real database-backed aggregations only.
