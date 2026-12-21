# REST API Contracts (`/api/v1`)

Base URL: `/api/v1`  
Content-Type: `application/json` (except avatar upload `multipart/form-data`)  
Interactive OpenAPI Docs: `/api/v1/docs` (disabled or gated in hardened production if desired via `ENABLE_DOCS=false`)

## Standard Error Format

```json
{
  "error": {
    "code": "validation_error",
    "message": "Human-readable description",
    "details": [{ "field": "email", "issue": "value is not a valid email address" }],
    "request_id": "req_01J..."
  }
}
```

## Pagination Envelope

```json
{
  "items": [],
  "meta": {
    "page": 1,
    "page_size": 20,
    "total": 42,
    "total_pages": 3
  }
}
```

---

## 1. Authentication (`/api/v1/auth`)

| Method | Endpoint | Auth | Purpose | Status Codes |
|---|---|---|---|---|
| `GET` | `/auth/csrf` | Public | Issues/returns double-submit CSRF cookie & token | `200` |
| `GET` | `/auth/providers` | Public | Reports configured auth providers (e.g., whether Google OAuth client ID is active) | `200` |
| `POST` | `/auth/register` | Public + CSRF | Register user, create profile/prefs/default categories, send verification email | `201`, `409`, `422`, `429` |
| `POST` | `/auth/login` | Public + CSRF | Verify Argon2id password, handle lockout, issue HTTP-only cookies | `200`, `401`, `423`, `429` |
| `POST` | `/auth/google` | Public + CSRF | Verify Google ID token (`credential`) or auth code, sign in or register | `200`, `400`, `401`, `503` |
| `POST` | `/auth/logout` | Cookie + CSRF | Revoke current session and clear cookies | `200` |
| `POST` | `/auth/refresh` | Refresh Cookie + CSRF | Rotate refresh token; revoke family on reuse | `200`, `401` |
| `POST` | `/auth/forgot-password` | Public + CSRF | Always returns generic message; emails reset link if account exists | `200`, `429` |
| `POST` | `/auth/reset-password` | Public + CSRF | Validate token, update Argon2id hash, revoke all sessions | `200`, `400`, `422` |
| `POST` | `/auth/verify-email` | Public + CSRF | Consume hashed verification token, mark `email_verified_at` | `200`, `400` |
| `POST` | `/auth/resend-verification` | Cookie/Email + CSRF | Rate-limited resend of email verification link | `200`, `429` |

## 2. Users, Profile, Preferences & Sessions (`/api/v1/users`)

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/users/me` | Current user account, profile, preferences, connected providers, verification status |
| `PATCH` | `/users/me` | Update profile fields (`full_name`, `job_title`, `timezone`, `bio`) and/or email (triggers re-verification) |
| `DELETE` | `/users/me` | Delete account (requires password confirmation or `"DELETE"` confirmation for Google-only accounts) |
| `PATCH` | `/users/me/password` | Change password (requires current password unless OAuth-only setting first password); revokes other sessions |
| `POST` | `/users/me/avatar` | Upload validated avatar image (`png/jpeg/webp`, max 2MB, magic-byte checked) |
| `DELETE` | `/users/me/avatar` | Remove uploaded avatar |
| `GET` | `/users/me/preferences` | Fetch theme, notification, and calendar preferences |
| `PATCH` | `/users/me/preferences` | Update preferences |
| `GET` | `/users/me/sessions` | List active sessions with `is_current` indicator |
| `DELETE` | `/users/me/sessions/{session_id}` | Revoke a specific session |
| `DELETE` | `/users/me/sessions` | Revoke all sessions except current |
| `DELETE` | `/users/me/google` | Disconnect Google provider (only allowed if user has a local password set) |

## 3. Categories & Tags (`/api/v1/categories`, `/api/v1/tags`)

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/categories` | List user's categories with tracker counts |
| `POST` | `/categories` | Create category |
| `PATCH` | `/categories/{id}` | Rename / recolor / reorder category |
| `DELETE` | `/categories/{id}` | Delete category (trackers set to Uncategorized) |
| `GET` | `/tags` | List user's tags with tracker counts |
| `POST` | `/tags` | Create tag |
| `PATCH` | `/tags/{id}` | Update tag |
| `DELETE` | `/tags/{id}` | Delete tag (cascades join rows) |

## 4. Trackers (`/api/v1/trackers`)

| Method | Endpoint | Query / Body | Purpose |
|---|---|---|---|
| `GET` | `/trackers` | `page`, `page_size`, `q`, `status`, `priority`, `category_id`, `tag_id`, `archived`, `overdue`, `sort_by`, `sort_dir` | Paginated filtered list (user-isolated) |
| `POST` | `/trackers` | Title, desc, category, tags, priority, status, unit, target, current, start/due dates | Create tracker + initial progress entry (if `current > 0`) + activity log |
| `GET` | `/trackers/{id}` | — | Full tracker details + category + tags + recent progress count |
| `PATCH` | `/trackers/{id}` | Partial update | Update tracker metadata, auto-log status changes & completion notifications |
| `DELETE` | `/trackers/{id}` | `?hard=false` | Soft-delete (or hard-delete with `hard=true`) + activity log |
| `POST` | `/trackers/{id}/archive` | — | Archive tracker |
| `POST` | `/trackers/{id}/restore` | — | Restore archived tracker to previous/in_progress status |

## 5. Progress Tracking (`/api/v1/trackers/{id}/progress`)

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/trackers/{id}/progress` | Append historical progress entry (`mode: "set" | "increment"`, `value`, `note`, `entry_date`); transactionally updates tracker rollup, status, `completed_at`, activity log, and completion notification |
| `GET` | `/trackers/{id}/progress` | Paginated historical progress entries + weekly/monthly rolled-up summaries |
| `DELETE` | `/trackers/{id}/progress/{entry_id}` | Delete a progress entry and transactionally recompute tracker progress from remaining history |

## 6. Dashboard, Analytics & Activity

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/dashboard` | Real DB-computed KPIs (total, completed, pending, overdue, completion_pct), 7-day activity, 30-day progress trend, upcoming deadlines, recent activity, category summary |
| `GET` | `/analytics` | `?range=7d|30d|90d|1y` — completion trends, activity distribution, productivity by weekday, weekly comparison (this week vs last week), monthly comparison (this month vs last month), category performance, progress over time, active streak |
| `GET` | `/activity` | Paginated user `activity_logs` with `action`, `tracker_id`, `date_from`, `date_to` filters |

## 7. Notifications (`/api/v1/notifications`)

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/notifications` | Paginated notifications + `unread_count` + `unread_only` filter |
| `PATCH` | `/notifications/{id}` | Mark single notification read/unread |
| `POST` | `/notifications/read-all` | Mark all unread notifications read |
| `DELETE` | `/notifications/{id}` | Delete notification |

## 8. Health (`/api/v1/health`)

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health/live` | Liveness probe (process running) |
| `GET` | `/health/ready` | Readiness probe (verifies database query + Redis status) |
