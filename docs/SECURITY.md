# Security Architecture & OWASP Alignment

| Threat / OWASP Category | Control Implemented |
|---|---|
| **A01 Broken Access Control / IDOR** | Every repository query mandates `user_id == current_user.id`. Cross-user lookups return `404` (no UUID existence oracle). Category/tag assignment verifies ownership. Frontend filtering is never relied on for security. |
| **A02 Cryptographic Failures** | Passwords hashed with **Argon2id** (`argon2-cffi`, OWASP-aligned parameters + transparent rehash upgrade). Opaque refresh/reset/verification tokens stored exclusively as **SHA-256 hashes**. JWTs signed with `HS256` and verified with strict `iss`, `aud`, `exp`, `iat`, `type` claims. |
| **A03 Injection** | 100% parameterized SQLAlchemy 2.0 ORM queries; zero raw string SQL interpolation. Strict Pydantic v2 input validation and SQL `CHECK` constraints. HTML escaping in email templates. |
| **A04 Insecure Design** | Immutable `progress_entries` log with transactional rollup recalculation. Anti-enumeration generic `200` on `/auth/forgot-password` and dummy Argon2id verification on missing emails. Refresh token family **reuse detection** revokes entire compromised session families. |
| **A05 Security Misconfiguration** | Strict production settings validator blocks weak secrets, SQLite, missing Redis, `DEBUG=true`, or `COOKIE_SECURE=false`. Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `CSP`, `HSTS` in prod, `Cache-Control: no-store` on API). Non-root Docker users. |
| **A06 Vulnerable Components** | Locked version ranges; run `npm audit` and `pip-audit` in release pipelines. |
| **A07 Identification & Authentication** | HTTP-only `SameSite=Lax` cookies (zero tokens in `localStorage`). Double-submit CSRF cookie + `X-CSRF-Token` header + `Origin` verification on all unsafe HTTP methods. Brute-force progressive lockout (`423 Locked` + `Retry-After`). Sliding-window rate limiting on auth and API routes. Google ID tokens verified cryptographically server-side. |
| **A08 Integrity Failures** | Password reset and password change revoke prior active sessions. Email verification tokens expire in 24h and are single-use. Reset tokens expire in 60m and are single-use. |
| **A09 Logging & Monitoring** | Structured JSON logging in production with request ID correlation (`X-Request-ID`), secret key redaction (`password`, `token`, `cookie`, `authorization`, etc.), and persistent `activity_logs` audit records for account/security actions. |
| **A10 SSRF / File Upload Safety** | Avatar uploads enforce size cap (2 MiB), MIME allowlist (`png/jpeg/webp`), magic-byte decode via Pillow, full image re-encoding to WebP (strips EXIF & executable polyglots), random UUID filenames, and path-traversal guards on download. |

## Reporting & Production Hardening Notes
- Ensure `COOKIE_SECURE=true` and HTTPS termination in production.
- Disable public OpenAPI docs (`ENABLE_DOCS=false`) if internal-only API docs are preferred.
- Run database backups regularly and rotate `SECRET_KEY` on scheduled cadence.
