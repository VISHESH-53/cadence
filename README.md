# Cadence — Production-Grade SaaS Tracker Platform

Cadence is a full-stack, multi-tenant progress and goal tracking platform engineered with a clean modular monolith architecture, database-backed analytics, immutable progress history, and defense-in-depth authentication.

## Architecture & Documentation

- [System Architecture & ADRs](docs/ARCHITECTURE.md)
- [Database Schema & ER Diagram](docs/DATABASE_ERD.md)
- [REST API Contracts](docs/API_CONTRACTS.md)
- [Security & OWASP Alignment](docs/SECURITY.md)
- [Deployment Guide](infrastructure/deployment/DEPLOYMENT.md)
- [Development Checklist](docs/DEVELOPMENT_CHECKLIST.md)

## Tech Stack

- **Frontend:** Next.js 15 (App Router), React 19, TypeScript (strict), Tailwind CSS v4, Radix UI / shadcn-style primitives, Lucide Icons, React Hook Form, Zod, TanStack Query v5, Recharts
- **Backend:** Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Celery + Beat
- **Database & Infra:** PostgreSQL 16 (46 normalized application tables across Alembic revisions `20261219_0001`, `20261219_0002`, and `20261221_0003`), Redis 7 (cache, sliding-window rate limiting, Celery broker)
- **Auth & Security:** Argon2id, HTTP-only JWT access cookies, rotating hashed refresh tokens with reuse detection, double-submit CSRF + Origin validation, Google OAuth 2.0 (`google-auth`), email verification, password reset, account lockout, session management
- **Testing:** Pytest (backend integration, auth, security, IDOR, migrations), Vitest + React Testing Library (frontend), Playwright (end-to-end)

## Key Features

- **Real Authentication Suite:** Email/password registration & login, Google OAuth 2.0 verification, email verification flow, forgot/reset password, active session management, refresh token rotation & reuse detection, account deletion.
- **Database-Driven Dashboard (`Overview`):** Active/completed/pending/overdue counts, completion %, average progress, active streak, 7-day activity chart, 6-month trend, category progress snapshot, upcoming deadlines, recent activity feed.
- **Calendar (`/calendar`):** Day, Week, Month, and Agenda views with DST-safe user timezone conversion, layer toggles (tasks & deadlines, habits, focus sessions, milestones & goals), recurring events (`daily`/`weekly`/`monthly`/`weekdays`), drag-and-drop rescheduling (updating real DB records), keyboard shortcuts (`←`, `→`, `T`, `D`, `W`, `M`, `A`), and detail drawer.
- **My Day (`/my-day`):** Smart daily planner with Top 3 priorities, timezone-accurate daily timeline, tasks due today with manual time-slot blocking, overdue tasks with explicit user reschedule (never auto-moved), habit checklist, active goals, focus progress target, daily goals, and scratchpad notes.
- **Advanced Task Management (`/tasks`):** 8 views (`Inbox`, `Today`, `Upcoming`, `All`, `Completed`, `Overdue`, `By Priority`, `By Project`), subtasks, cycle-checked dependencies, recurring task occurrences, templates, comments, notes, reminders, estimated/actual duration, duplication, bulk edit/delete, saved filters, and global Quick Add (`N`) with natural date preview.
- **Projects & Kanban (`/projects`, `/projects/[id]`):** Project overview, task list, drag-and-drop Kanban board, milestones, timeline, notes, archive, completion %, and focus rollup without duplicating tasks.
- **Habits (`/habits`, `/habits/[id]`):** Weekly habit grid, 90-day heatmap, schedule-aware current/longest streaks honoring rest days & timezone, pause/resume, boolean/numeric/duration tracking, reminders, weekly consistency report, and non-destructive schedule edits preserving historical logs.
- **Goals (`/goals`):** Goal milestones, append-only progress history, deadlines, categories, priorities, and non-duplicating task/habit links.
- **Focus Timer (`/focus`):** Pomodoro, short break, long break, and custom durations backed by server timestamps (survives page refreshes), pause/resume/interrupt/complete/stop/reset, session notes, task/project links, history, and daily/weekly/monthly focus analytics.
- **Tracker Management (`/trackers`, `/trackers/[id]`):** Create, edit, archive, restore, soft/hard delete trackers with custom categories, tags, priorities, statuses, metric units (`percent`, `count`, `hours`, `boolean`, `custom`), deadlines, search, filters, multi-column sorting, pagination, and immutable `progress_entries` history with exact transactional recalculation.
- **Global Search & Command Palette (`Cmd+K` / `Ctrl+K`):** Keyboard-accessible live backend search across tasks, projects, habits, goals, and calendar events plus quick navigation/creation commands.
- **Extended Analytics (`/analytics`):** Toggle between **Productivity Score** (transparent weighted formula: Tasks 40%, Habits 30%, Focus 20%, Goals 10% across `7d`, `30d`, `90d`, `1y`, or custom date range) and **Trackers** analytics (comparisons, weekday productivity patterns, status distribution, category performance, streaks).
- **Notifications & Background Jobs (`/notifications`):** In-app notification center, unread badge, mark read/all read, delete, per-type preferences (`deadline`, `task`, `habit`, `goal`, `milestone`, `focus`), and deduped Celery Beat reminder scans plus expired token/session cleanup.
- **AI LifeOS (`/ai-onboarding`, `/ai-profile`, `/ai-assistant`, `/ai-planner`, `/weekly-planning`):** Provider-independent hybrid AI assistant (`openai`, `anthropic`, `gemini`, `openrouter`, `ollama`, `custom`) + deterministic 5-layer planning engine (context → constraints → LLM reasoning → overlap/workload/travel validator → user approval & diffs), conversational onboarding (`Let AI understand your life`), 12-category persistent personal memory distinguishing confirmed facts from AI-inferred suggestions, Fernet-encrypted saved locations, travel conflict detection (optional Google Maps Routes API; never invents durations), tool-calling assistant requiring approval for mutations, daily briefings, evening reviews, weekly plans/reviews, privacy disable/reset/export controls, token/cost logging, and opt-in idempotent Celery Beat automation.
- **User Settings (`/settings`):** Profile editing, safe server-side re-encoded avatar upload (PNG/JPEG/WebP -> WebP), password change, Google link status, timezone, daily focus target, theme (`system`/`light`/`dark`), notification preferences, category/tag management, session revocation, and permanent account deletion.

## Quick Start (Docker Compose — Recommended)

```bash
cp .env.example .env
# Edit .env to set strong SECRET_KEY and POSTGRES_PASSWORD
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend API Docs: `http://localhost:8000/api/v1/docs`
- Health / Readiness: `http://localhost:8000/api/v1/health/ready`

## Local Development (Without Docker)

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

> If PostgreSQL is unavailable locally, you can point `DATABASE_URL=sqlite:///./cadence_dev.db` and `REDIS_ENABLED=false` strictly for local development. Production startup enforces PostgreSQL, Redis, strong `SECRET_KEY`, and `COOKIE_SECURE=true`.

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```

Visit `http://localhost:3000`. Next.js automatically proxies `/api/v1/*` to `http://127.0.0.1:8000/api/v1/*` so cookies stay first-party.

## Running Automated Tests

Current verified counts: Backend `pytest` **20 passed** (`0 ruff` issues) · Frontend `vitest` **4 files / 14 passed** (`0` TS errors, 22 Next.js routes built) · Playwright E2E **2/2 passed** · PostgreSQL offline DDL verified across **35 application tables** (+ `alembic_version`).

```bash
# Backend lint + tests
cd backend
ruff check app tests
pytest -v

# Frontend typecheck + unit/component tests + production build
cd frontend
npm run typecheck
npm run test
npm run build

# End-to-end tests (with backend + frontend running)
npm run test:e2e
```

## External Integrations Configuration

- **Google OAuth 2.0:** Set `GOOGLE_CLIENT_ID` (backend) and `NEXT_PUBLIC_GOOGLE_CLIENT_ID` (frontend). Without these credentials, the server honestly reports Google OAuth as unconfigured (`503 google_oauth_unconfigured`) instead of simulating login.
- **SMTP Email:** Set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL` for real verification, password reset, and deadline reminder emails.
- **AI LifeOS LLM Provider:** Set `AI_PROVIDER` (`openai`, `anthropic`, `gemini`, `openrouter`, `ollama`, or `custom`), `AI_API_KEY` (not needed for local `ollama`), optional `AI_MODEL` and `AI_BASE_URL`, plus optional `DATA_ENCRYPTION_KEY` (otherwise HKDF-derived from `SECRET_KEY`). Without LLM credentials, Cadence honestly runs in `deterministic` DB-backed mode rather than simulating LLM output.
- **Google Maps Routing:** Set `GOOGLE_MAPS_API_KEY` for real route durations via Routes API v2. Without it, travel durations remain unestimated (`estimate_unknown`) unless entered manually.
