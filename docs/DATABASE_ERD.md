# Database Architecture & Entity-Relationship Diagram

Primary engine: **PostgreSQL 16+**  
ORM: **SQLAlchemy 2.0**  
Migrations: **Alembic** (version-controlled under `backend/migrations/`)

---

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--|| user_profiles : "has profile"
    users ||--|| user_preferences : "has preferences"
    users ||--o{ tracker_categories : "owns"
    users ||--o{ tracker_tags : "owns"
    users ||--o{ trackers : "owns"
    users ||--o{ progress_entries : "logs"
    users ||--o{ activity_logs : "generates"
    users ||--o{ notifications : "receives"
    users ||--o{ user_sessions : "maintains"
    users ||--o{ password_reset_tokens : "requests"
    users ||--o{ email_verification_tokens : "verifies"

    tracker_categories ||--o{ trackers : "categorizes"
    trackers ||--o{ tracker_tag_relations : "tagged by"
    tracker_tags ||--o{ tracker_tag_relations : "applied to"
    trackers ||--o{ progress_entries : "tracks history"
    trackers ||--o{ activity_logs : "referenced by"
    trackers ||--o{ notifications : "triggers"

    users {
        uuid id PK
        varchar email UK
        timestamptz email_verified_at
        varchar password_hash "nullable (OAuth)"
        varchar google_sub UK "nullable"
        varchar auth_provider "email | google | both"
        varchar role "user | admin"
        boolean is_active
        int failed_login_attempts
        timestamptz locked_until
        timestamptz last_login_at
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at "nullable"
    }

    user_profiles {
        uuid id PK
        uuid user_id FK, UK
        varchar full_name
        varchar avatar_url "nullable"
        varchar job_title "nullable"
        varchar timezone
        text bio "nullable"
        timestamptz created_at
        timestamptz updated_at
    }

    user_preferences {
        uuid id PK
        uuid user_id FK, UK
        varchar theme "system | light | dark"
        boolean email_notifications
        boolean deadline_reminders
        boolean status_change_notifications
        boolean completion_notifications
        int reminder_hours_before
        varchar week_starts_on "monday | sunday"
        boolean compact_mode
        timestamptz created_at
        timestamptz updated_at
    }

    tracker_categories {
        uuid id PK
        uuid user_id FK
        varchar name
        varchar slug
        varchar color "semantic token"
        varchar description "nullable"
        int sort_order
        boolean is_default
        timestamptz created_at
        timestamptz updated_at
    }

    tracker_tags {
        uuid id PK
        uuid user_id FK
        varchar name
        varchar color
        timestamptz created_at
        timestamptz updated_at
    }

    trackers {
        uuid id PK
        uuid user_id FK
        uuid category_id FK "nullable SET NULL"
        varchar title
        text description "nullable"
        varchar status "not_started|in_progress|paused|completed|archived"
        varchar priority "low|medium|high|urgent"
        varchar metric_unit "percent|count|hours|boolean|custom"
        varchar custom_unit_label "nullable"
        numeric target_value
        numeric current_value
        numeric progress_pct "0.00 - 100.00"
        date start_date "nullable"
        timestamptz due_date "nullable"
        timestamptz completed_at "nullable"
        boolean is_archived
        timestamptz archived_at "nullable"
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at "nullable"
    }

    tracker_tag_relations {
        uuid tracker_id PK, FK
        uuid tag_id PK, FK
        timestamptz created_at
    }

    progress_entries {
        uuid id PK
        uuid user_id FK
        uuid tracker_id FK
        numeric delta_value
        numeric recorded_value
        numeric progress_pct
        text note "nullable"
        date entry_date
        timestamptz logged_at
        timestamptz created_at
    }

    activity_logs {
        uuid id PK
        uuid user_id FK
        uuid tracker_id FK "nullable SET NULL"
        varchar action
        varchar entity_type
        uuid entity_id "nullable"
        varchar summary
        jsonb metadata_json "nullable"
        varchar ip_address "nullable"
        varchar user_agent "nullable"
        timestamptz created_at
    }

    notifications {
        uuid id PK
        uuid user_id FK
        uuid tracker_id FK "nullable SET NULL"
        varchar type
        varchar title
        text message
        boolean is_read
        timestamptz read_at "nullable"
        varchar dedupe_key UK "nullable"
        timestamptz created_at
    }

    user_sessions {
        uuid id PK
        uuid user_id FK
        uuid family_id
        varchar refresh_token_hash UK
        varchar previous_token_hash "nullable"
        varchar ip_address "nullable"
        varchar user_agent "nullable"
        boolean remember_me
        timestamptz last_active_at
        timestamptz expires_at
        timestamptz revoked_at "nullable"
        varchar revoke_reason "nullable"
        timestamptz created_at
    }

    password_reset_tokens {
        uuid id PK
        uuid user_id FK
        varchar token_hash UK
        timestamptz expires_at
        timestamptz used_at "nullable"
        varchar requested_ip "nullable"
        timestamptz created_at
    }

    email_verification_tokens {
        uuid id PK
        uuid user_id FK
        varchar email
        varchar token_hash UK
        timestamptz expires_at
        timestamptz used_at "nullable"
        timestamptz created_at
    }
```

---

## 2. Relationship Explanations & Cascade Rules

| Parent -> Child | Cardinality | On Delete | Rationale |
|---|---|---|---|
| `users -> user_profiles` | 1:1 | `CASCADE` | Profile cannot exist without owning account. |
| `users -> user_preferences` | 1:1 | `CASCADE` | Preferences are strictly account-scoped. |
| `users -> tracker_categories` | 1:N | `CASCADE` | Categories belong to individual users; removed on account deletion. |
| `users -> tracker_tags` | 1:N | `CASCADE` | Tags belong to individual users. |
| `users -> trackers` | 1:N | `CASCADE` | Strict ownership isolation; hard delete of user removes trackers. |
| `tracker_categories -> trackers` | 1:N | `SET NULL` | Deleting a category preserves user trackers (moved to Uncategorized). |
| `trackers <-> tracker_tags` | M:N via `tracker_tag_relations` | `CASCADE` | Deleting either tracker or tag cleanly removes join rows. |
| `trackers -> progress_entries` | 1:N | `CASCADE` | History belongs to the tracker; hard deleting a tracker cleans history. Soft-deleting preserves history. |
| `trackers -> activity_logs` | 1:N | `SET NULL` | Audit history remains readable even if a tracker is permanently deleted. |
| `trackers -> notifications` | 1:N | `SET NULL` | Delivered notifications remain readable even if a tracker is deleted. |
| `users -> user_sessions` | 1:N | `CASCADE` | Deleting user immediately invalidates all sessions. |
| `users -> password_reset_tokens` | 1:N | `CASCADE` | Orphan tokens cannot exist. |
| `users -> email_verification_tokens` | 1:N | `CASCADE` | Orphan tokens cannot exist. |

---

## 3. Indexing Strategy

1. **`users`**: unique indexes on `lower(email)` (normalized lowercase storage) and `google_sub`.
2. **`tracker_categories`**: unique `(user_id, slug)`, index `(user_id, sort_order)`.
3. **`tracker_tags`**: unique `(user_id, lower(name))` / normalized lowercase `name`.
4. **`trackers`**:
   - `(user_id, deleted_at, is_archived, status)` — main list filtering.
   - `(user_id, deleted_at, due_date)` — upcoming deadlines & overdue detection.
   - `(user_id, deleted_at, category_id)` — category filtering & analytics breakdown.
   - `(user_id, deleted_at, priority)` — priority filtering/sorting.
   - `(due_date, status, is_archived, deleted_at)` — Celery reminder scan.
5. **`progress_entries`**:
   - `(user_id, entry_date)` — weekly/monthly analytics & streaks.
   - `(tracker_id, logged_at)` — tracker detail history timeline.
6. **`activity_logs`**:
   - `(user_id, created_at DESC)` — activity timeline pagination.
   - `(tracker_id, created_at DESC)` — per-tracker activity feed.
7. **`notifications`**:
   - `(user_id, is_read, created_at DESC)` — unread count badge & dropdown.
   - unique `dedupe_key` — prevents duplicate deadline reminder spam from repeated Beat ticks.
8. **`user_sessions`**:
   - unique `refresh_token_hash`, index `previous_token_hash`, index `(user_id, revoked_at)`, index `family_id`.
9. **Verification & Reset Tokens**: unique `token_hash`, index `(user_id, expires_at)`.

---

## 4. Check Constraints & Data Integrity

- `trackers.progress_pct >= 0 AND trackers.progress_pct <= 100`
- `trackers.target_value > 0`
- `trackers.current_value >= 0`
- `progress_entries.progress_pct >= 0 AND progress_entries.progress_pct <= 100`
- `progress_entries.recorded_value >= 0`
- `user_preferences.reminder_hours_before BETWEEN 1 AND 168`
- Enumerated string fields validated by both SQL `CHECK` constraints and Pydantic `Literal` / Python `StrEnum` types.

---

## 5. Multi-Tenant / User-Level Isolation Guarantees

Every repository query targeting user-owned data accepts `user_id: UUID` as a **mandatory** parameter and includes `.where(Model.user_id == user_id)`.
- Cross-user tracker lookup returns `404 Not Found` (never `403`, preventing UUID existence oracle).
- Category and tag assignment during tracker create/update verifies that every referenced `category_id` and `tag_id` belongs to `current_user.id`.
- Avatar files are stored with random UUID filenames scoped safely outside executable paths and served with `X-Content-Type-Options: nosniff`.
