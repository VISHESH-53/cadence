# Production Deployment Guide — Cadence

This guide covers deploying Cadence to a real production environment with managed PostgreSQL, managed Redis, HTTPS, background workers, secret management, and monitoring.

---

## 1. Recommended Topology

| Layer | Recommended Service | Notes |
|---|---|---|
| **Frontend** | Vercel (or Docker on Cloud Run / ECS) | Next.js App Router standalone build |
| **Backend API** | Google Cloud Run / AWS ECS Fargate / Railway / Render | `infrastructure/docker/backend.Dockerfile`, run behind HTTPS |
| **Workers** | Managed container (`celery worker` + `celery beat`) | Same image as backend with overridden `CMD` |
| **Database** | Managed PostgreSQL 16 (RDS / Cloud SQL / Neon / Supabase) | Enable automated daily backups + SSL (`?sslmode=require`) |
| **Cache & Queue** | Managed Redis 7 (ElastiCache / Memorystore / Upstash) | TLS enabled (`rediss://...`), persistence enabled |
| **Email** | Resend / Postmark / AWS SES / SendGrid | SMTP credentials injected via secret manager |
| **Error Monitoring** | Sentry or OpenTelemetry collector | Add SDK / exporter endpoint as desired |

---

## 2. Required Production Environment Variables

### Backend API & Workers
```env
ENVIRONMENT=production
DEBUG=false
ENABLE_DOCS=false
LOG_LEVEL=INFO

SECRET_KEY=<64-char cryptographically random value>
COOKIE_SECURE=true
COOKIE_SAMESITE=lax

FRONTEND_URL=https://app.yourdomain.com
ALLOWED_ORIGINS=https://app.yourdomain.com

DATABASE_URL=postgresql+psycopg://<user>:<pass>@<host>:5432/cadence?sslmode=require
REDIS_ENABLED=true
REDIS_URL=rediss://<user>:<pass>@<host>:6379/0
CELERY_BROKER_URL=rediss://<user>:<pass>@<host>:6379/0
CELERY_RESULT_BACKEND=rediss://<user>:<pass>@<host>:6379/1

GOOGLE_CLIENT_ID=<oauth-client-id>.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=<oauth-client-secret>

SMTP_HOST=smtp.resend.com
SMTP_PORT=587
SMTP_USERNAME=resend
SMTP_PASSWORD=<smtp-api-key>
SMTP_USE_TLS=true
SMTP_FROM_EMAIL=noreply@yourdomain.com
SMTP_FROM_NAME=Cadence
```

> **Startup Guard:** In `ENVIRONMENT=production`, FastAPI refuses to boot if `SECRET_KEY` is weak/placeholder, `COOKIE_SECURE` is `false`, `DEBUG` is `true`, `DATABASE_URL` uses SQLite, or `REDIS_URL` is missing.

### Frontend
```env
NEXT_PUBLIC_API_URL=/api/v1
BACKEND_INTERNAL_URL=https://api.yourdomain.com
NEXT_PUBLIC_GOOGLE_CLIENT_ID=<oauth-client-id>.apps.googleusercontent.com
```

> Using `NEXT_PUBLIC_API_URL=/api/v1` with Next.js rewrites keeps HTTP-only auth cookies strictly first-party (`SameSite=Lax`) across desktop and mobile browsers (including Safari ITP).

---

## 3. Database Migrations

Always run migrations as a release/pre-deploy job before rolling new API instances:

```bash
alembic upgrade head
```

Never run `Base.metadata.create_all()` in production.

---

## 4. Google OAuth 2.0 Setup

1. Open **Google Cloud Console -> APIs & Services -> Credentials**.
2. Create an **OAuth 2.0 Client ID** (Application type: **Web application**).
3. Add **Authorized JavaScript origins**:
   - `http://localhost:3000` (development)
   - `https://app.yourdomain.com` (production)
4. Configure the OAuth consent screen (`email`, `profile`, `openid`).
5. Set `GOOGLE_CLIENT_ID` on the backend and `NEXT_PUBLIC_GOOGLE_CLIENT_ID` on the frontend.

The backend verifies every Google ID token cryptographically using Google's public JWKS (`google-auth`), checking signature, `aud`, `iss`, `exp`, and `email_verified`.

---

## 5. Health Probes & Zero-Downtime Rollouts

- **Liveness:** `GET /api/v1/health/live` -> `200 { "status": "ok" }`
- **Readiness:** `GET /api/v1/health/ready` -> verifies `SELECT 1` on PostgreSQL and Redis `PING`; returns `503` in production if either is unavailable.

---

## 6. Avatar Storage Note

Local disk uploads (`/app/uploads/avatars`) work in single-instance Docker Compose with the `uploads_data` volume. For multi-replica Cloud Run/ECS deployments, mount shared storage or swap `UserService.upload_avatar` to S3 / GCS / Cloudflare R2 with signed public CDN URLs.

---

## 7. Production Checklist

- [ ] TLS/HTTPS enforced via reverse proxy / load balancer (HSTS automatically enabled in `production`).
- [ ] Secrets stored in Secret Manager / Parameter Store (never baked into images).
- [ ] Automated PostgreSQL backups & point-in-time recovery enabled.
- [ ] `alembic upgrade head` executed before rolling traffic.
- [ ] Exactly one `celery beat` scheduler replica running alongside scaled `celery worker` replicas.
- [ ] SPF, DKIM, and DMARC configured for `SMTP_FROM_EMAIL` domain.
- [ ] Structured JSON logs shipped to Cloud Logging / Datadog / Loki.
- [ ] Alerts configured on HTTP 5xx rate, `/health/ready` failures, and Celery queue lag.
