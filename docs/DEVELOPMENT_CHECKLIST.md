# Development Checklist — Cadence Tracker Platform

## Phase 1: Architecture
- [x] Inspect workspace and local toolchain (`Python 3.14.3`, `Git`, `winget`, `choco`; portable Node.js `v24.24.0` installed user-scoped)
- [x] Define modular monolith architecture & ADRs (`docs/ARCHITECTURE.md`)
- [x] Design normalized 13-table PostgreSQL schema & ER diagram (`docs/DATABASE_ERD.md`)
- [x] Define authentication, cookie, refresh rotation, and CSRF flows
- [x] Define REST API contracts (`docs/API_CONTRACTS.md`)
- [x] Define design system ("Cadence")

## Phase 2: Backend Foundation
- [x] Set up Python virtualenv and install FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, psycopg, argon2-cffi, pyjwt, google-auth, redis, celery, pillow, pytest, ruff
- [x] Implement `core/` (config with production guard, security, structured logging, exceptions, database, redis with backoff fallback, email, sliding-window rate limiter)
- [x] Implement all 13 SQLAlchemy 2.0 models with constraints & indexes
- [x] Configure Alembic & create version-controlled initial migration (`20261219_0001`)
- [x] Implement repositories & services (auth, users, sessions, tokens, trackers, progress, analytics, engagement)
- [x] Implement middleware (request ID, security headers, CORS, error handling)
- [x] Implement `/api/v1/auth`, `/api/v1/users`, `/api/v1/health`
- [x] Pass backend auth, security, migration, and Ruff checks (`14/14 pytest`, `0 ruff issues`)

## Phase 3: Frontend Foundation
- [x] Bootstrap Next.js 15 + React 19 + TypeScript strict + Tailwind v4 + Radix primitives + Lucide + RHF + Zod + TanStack Query + Recharts
- [x] Implement design tokens (light/dark themes) and UI primitives
- [x] Implement centralized API client (HTTP-only cookies, CSRF, single-flight silent token refresh)
- [x] Build Login, Register, Forgot Password, Reset Password, Verify Email screens
- [x] Implement route protection & auth session context

## Phase 4: Core Functionality
- [x] Backend: categories, tags, trackers CRUD, archive/restore, soft/hard delete
- [x] Backend: immutable progress entries & transactional recalculation
- [x] Backend: dashboard KPIs, analytics queries, activity logs, notifications
- [x] Backend: Celery worker & beat tasks (deduped deadline reminders, cleanup, emails)
- [x] Frontend: Overview Dashboard (real DB metrics & charts)
- [x] Frontend: My Trackers (search, filter, sort, paginate, create/edit/archive/delete)
- [x] Frontend: Tracker Detail (progress logging, history, delete entry recalculation, tags)
- [x] Frontend: Analytics (`7d|30d|90d|1y`, real trends, comparisons, distributions, weekday patterns)
- [x] Frontend: Activity Timeline
- [x] Frontend: Notifications Center & Topbar popover
- [x] Frontend: Settings (profile, avatar upload, password, Google status, preferences, categories/tags, sessions, account deletion)

## Phase 5: Integration & Verification
- [x] Connect every UI action to real backend APIs (zero mock data or dead buttons)
- [x] Verify loading, error, empty states, and database persistence across reloads/sessions
- [x] Verify responsive layouts visually on desktop (`1440x900`) and mobile (`390x844`)

## Phase 6: Security & Automated Testing
- [x] Pytest backend suite (`14 passed`, including IDOR isolation, CSRF, lockout, refresh reuse, avatar validation, Alembic upgrade/downgrade)
- [x] Vitest + React Testing Library suite (`3 files, 10 passed`)
- [x] Playwright E2E suite against live Next.js + FastAPI servers (`1/1 passed`, zero 5xx, zero storage tokens, zero mobile overflow)
- [x] OWASP security alignment documented (`docs/SECURITY.md`) & `npm audit --omit=dev` inspected
- [x] PostgreSQL migration DDL verified via `alembic upgrade head --sql` (live Postgres & Redis service containers configured in CI)

## Phase 7: Production Readiness
- [x] Multi-stage Dockerfiles (backend & frontend) + `docker-compose.yml` (Postgres, Redis, migrate, API, worker, beat, web)
- [x] GitHub Actions CI/CD workflow (`.github/workflows/ci.yml`)
- [x] `.env.example`, `.gitignore`, `infrastructure/deployment/DEPLOYMENT.md`, `README.md`
- [ ] External live credential verification (requires user-supplied `GOOGLE_CLIENT_ID` and `SMTP_*` credentials, plus Docker/Postgres/Redis runtime)

## Continuation Upgrade (v2): Full Productivity SaaS Platform
- [x] Phase 1: Audited existing v1 architecture, DB schema, auth, and UI design system (preserved in place with zero data loss)
- [x] Phase 2: Calendar module (`/calendar` — Day/Week/Month/Agenda, drag-and-drop reschedule, DST-safe TZ, recurring events, unified layers, keyboard shortcuts, detail drawer)
- [x] Phase 3: Smart Daily Planner (`/my-day` — Top 3 priorities, TZ-aware timeline, manual slot blocking, explicit overdue reschedule, habit checklist, goals, focus target, daily notes)
- [x] Phase 4: Advanced Task Management (`/tasks` — 8 views, subtasks, cycle-checked dependencies, recurring occurrences, templates, comments, bulk ops, duplicate, saved filters, Quick Add natural date preview)
- [x] Phase 5: Habit Tracker enhancements (`/habits`, `/habits/[id]` — weekly grid, 90d heatmap, schedule-aware streaks & rest days, pause/resume, boolean/numeric/duration, weekly report, non-destructive schedule edits)
- [x] Phase 6: Goals & Projects (`/goals`, `/projects`, `/projects/[id]` — milestones, progress history, non-duplicating task/habit links, Kanban drag-and-drop, timeline, notes, archive)
- [x] Phase 7: Focus Timer (`/focus` — server-timestamp persistence across refreshes, Pomodoro/breaks/custom, pause/resume/interrupt/complete/stop/reset, notes, task/project links, analytics)
- [x] Phase 8: Extended Analytics (`/analytics` — transparent 40/30/20/10 Productivity Score, custom date range, task/habit/focus/goal charts, Tracker analytics toggle)
- [x] Phase 9: Extended Notifications & Celery Beat reminders (`task_reminder`, `habit_reminder`, `goal_deadline`, `project_milestone`, `focus_complete` + 6 preference columns)
- [x] Phase 10: Global Search & Command Palette (`Cmd+K` / `Ctrl+K` live backend search + quick actions)
- [x] Phase 11–12: Alembic migration `20261219_0002` (22 new tables, `user_preferences` cols, expanded `ck_notifications_type`); applied cleanly to `cadence_dev.db` (all v1 rows preserved) and verified offline PostgreSQL DDL (36 tables incl. `alembic_version`)
- [x] Phase 13: Security & IDOR audit across all new modules (`test_cross_user_isolation_all_new_modules` + CSRF/auth checks)
- [x] Phase 14–15: Tests & live verification — Backend `ruff` `0` issues, `pytest` `20 passed`; Frontend `typecheck` `0` errors, `vitest` `14 passed` (4 files), `next build` `22` routes, Playwright E2E `2/2 passed` (`0` server 5xx), screenshots visually inspected (`My Day` TZ & `Focus` control row fixed)

## AI LifeOS Upgrade (v3): Personal AI Assistant & Intelligent Daily Planner
- [x] Audited existing v2 models, config, `cryptography 51.0.1`, `httpx`, Celery worker, and frontend design tokens
- [x] Added reversible Alembic migration `20261221_0003` (11 new tables + expanded `ck_notifications_type`); applied cleanly to `cadence_dev.db` (`47` tables incl. `alembic_version`, 100% existing data preserved) and verified offline PostgreSQL DDL (`47` tables)
- [x] Implemented HKDF-Fernet field-level encryption (`core/encryption.py`) for saved location addresses + prompt-injection delimiters (`wrap_untrusted_data`)
- [x] Implemented provider-independent AI gateway (`ai_provider_service.py`) supporting OpenAI-compatible & Anthropic APIs, tool calling, JSON validation, retries, timeouts, rate limits, and token/cost logging (`ai_usage_logs`)
- [x] Implemented optional Google Maps Routes API v2 client & travel intent parser (`travel_routing_service.py`) that never invents travel durations
- [x] Implemented 5-layer hybrid planning engine (`ai_planning_engine.py`): selective context retrieval, deterministic constraint solver (sleep, work/college, commute, travel, chronotype, Pomodoro, breaks, flexible buffer), optional LLM narrative, validator (overlaps/duplicates/overloads/deadlines/travel conflicts), and approval + diff tracking (`ai_plan_changes`)
- [x] Implemented conversational onboarding, 12-category persistent memory (confirmed vs inferred), encrypted saved locations, tool-calling assistant requiring approval for mutations, daily briefings, evening reviews, weekly planning/reviews, export/reset/disable privacy controls, and idempotent Celery Beat hourly automation (`dispatch_ai_lifeos_automation`)
- [x] Built 5 new Next.js routes (`/ai-onboarding`, `/ai-profile`, `/ai-assistant`, `/ai-planner`, `/weekly-planning`), AI LifeOS sidebar group, and honest provider status banner
