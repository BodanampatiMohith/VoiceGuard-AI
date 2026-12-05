# Security Documentation

## 1. Security Overview

VoiceGuard AI implements defense-in-depth across authentication, authorization, data protection, and audit logging. The system is designed for compliance workloads where data integrity and access control are non-negotiable.

**Security layers:**
1. JWT-based authentication with short-lived access tokens
2. Role-based access control (RBAC) with three distinct roles
3. PII redaction before any data persists (Invariant I9)
4. Rate limiting on all endpoints
5. Structured audit logging of all authentication events
6. Input validation at every API boundary via Pydantic v2

---

## 2. Authentication System

### JWT Token Flow

```
POST /api/v1/auth/login
  → Verify email + bcrypt password hash
  → Generate ACCESS_TOKEN (1 hour, HS256)
  → Generate REFRESH_TOKEN (7 days, HS256)
  → Return {access_token, refresh_token, token_type, expires_in}

Frontend stores tokens in localStorage
  → Axios interceptor attaches: Authorization: Bearer <access_token>

On 401 response:
  → POST /api/v1/auth/refresh {refresh_token}
  → Rotate both tokens
  → Retry original request

On refresh failure:
  → Clear localStorage
  → Redirect to /login
```

### Token Configuration

| Token | Expiry | Algorithm | Secret |
|-------|--------|-----------|--------|
| Access Token | 60 minutes (configurable) | HS256 | `SECRET_KEY` from env |
| Refresh Token | 7 days (configurable) | HS256 | `SECRET_KEY` from env |

### Password Hashing

- Library: `passlib[bcrypt]` v1.7.4 + `bcrypt==4.0.1`
- Rounds: bcrypt default (12)
- **Important:** bcrypt v5.x is incompatible with passlib 1.7.4; pin to `bcrypt==4.0.1`

### Secret Key

```bash
# Generate a secure key:
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

If `SECRET_KEY` is not set in the environment, the application generates a random key at startup — this means all issued tokens are invalidated on restart. Always set a persistent `SECRET_KEY` in production.

---

## 3. Authorization Model (RBAC)

Three roles are enforced at the route level via dependency injection:

| Endpoint Group | ADMIN | COMPLIANCE_ANALYST | VIEWER |
|----------------|-------|--------------------|--------|
| `POST /calls` (ingest) | Yes | Yes | No |
| `GET /calls` (list/detail) | Yes | Yes | Yes |
| `GET /audits` | Yes | Yes | Yes |
| `POST /audits/{id}/feedback` | Yes | Yes | No |
| `POST /audits/{id}/reprocess` | Yes | Yes | No |
| `GET /alerts` | Yes | Yes | Yes |
| `PATCH /alerts/{id}` (acknowledge) | Yes | Yes | No |
| `GET /analytics/*` | Yes | Yes | Yes |
| `GET /policies` | Yes | Yes | Yes |
| `POST /policies` (create) | Yes | No | No |
| `PATCH /policies/{id}` (update) | Yes | No | No |
| `GET /users` | Yes | No | No |
| `POST /users` | Yes | No | No |
| `PATCH /users/{id}` | Yes | No | No |

### Dependency Functions (`security/dependencies.py`)

```python
get_current_user       # Any valid JWT → User object
require_admin          # Role must be ADMIN
require_analyst_or_admin  # Role must be ADMIN or COMPLIANCE_ANALYST
require_any            # Any authenticated user (all three roles)
```

---

## 4. Secret Management

### What Must Never Be Committed

| Secret | Description |
|--------|-------------|
| `SECRET_KEY` | JWT signing key |
| `DATABASE_URL` (with credentials) | Production DB connection string |
| `OPENAI_API_KEY` | LLM provider key |
| `REDIS_URL` | Celery broker URL |
| Any `.env` file | Environment variable overrides |

### File Policy

- `.env`, `.env.local`, `.env.production`, `.env.staging`, `*.env` are in `.gitignore` and must never be committed.
- `.env.example` is committed and contains only placeholder values — no real secrets.
- Database files (`*.db`, `*.sqlite`) are excluded from git.

### Environment Variables

```bash
# .env.example (committed — safe)
SECRET_KEY=change-me-use-python-secrets-token-urlsafe-32
DATABASE_URL=postgresql+asyncpg://user:pass@localhost/voiceguard
OPENAI_API_KEY=sk-...  # optional
```

---

## 5. PII Protection

**Invariant I9:** PII is redacted from call transcripts before the policy engine runs and before any data is stored.

### What Gets Redacted

| Data Type | Pattern | Replacement |
|-----------|---------|-------------|
| Credit card numbers | 13–16 digits, Luhn-validated | `[REDACTED_CC]` |
| Social Security Numbers | XXX-XX-XXXX | `[REDACTED_SSN]` |
| US phone numbers | Various formats including country code | `[REDACTED_PHONE]` |
| Email addresses | RFC-5321 simplified | `[REDACTED_EMAIL]` |

### Storage Policy

- Raw transcripts: stored as-is in `calls.raw_transcript` (analyst may need to review)
- Violation evidence: stored with PII already redacted
- Audit summaries: generated from redacted text only
- Logs: never contain transcript content

---

## 6. Rate Limiting

| Scope | Limit | Config Key |
|-------|-------|-----------|
| All API endpoints | 1,000 requests/minute | `RATE_LIMIT_CALLS_PER_MINUTE` |
| Auth endpoints (`/auth/*`) | 20 requests/minute | `RATE_LIMIT_AUTH_PER_MINUTE` |

Rate limits apply per IP address. Exceeded limits return HTTP 429 Too Many Requests.

---

## 7. Audit Logging

All authentication events are persisted to the `auth_events` table:

| Event | When Logged |
|-------|-------------|
| `login` | Successful authentication |
| `failed_login` | Invalid credentials (user exists) |
| `token_refresh` | Successful token rotation |
| `logout` | Explicit logout |

Each event stores: `user_id`, `event_type`, `ip_address`, `user_agent`, `created_at`.

Application-level events (call ingestion, audit completion, alert creation) are logged via `structlog` with structured key-value pairs to stdout/file.

---

## 8. CORS Policy

CORS is configured in `backend/app/main.py`. In development:
- Allowed origins: `http://localhost:3001`, `http://localhost:3000`

In production, `ALLOWED_ORIGINS` must be set to only your frontend domain. Never use `allow_origins=["*"]` in production.

---

## 9. Input Validation

All API request bodies are validated by Pydantic v2 models before reaching handler code:

- Type coercion: Pydantic enforces correct types (UUID, datetime, enum values)
- Enum validation: Invalid enum values are rejected with HTTP 422
- Required fields: Missing required fields return 422 with field-level errors
- String length limits: Set on critical fields (e.g., user_agent capped at 500 chars)
- EmailStr: Login endpoint validates email format before DB query

The API never executes business logic on un-validated input.

---

## 10. SQL Injection Prevention

The backend uses SQLAlchemy ORM throughout. All database queries use parameterized statements:

```python
# Safe — SQLAlchemy parameterizes automatically
result = await db.execute(
    select(User).where(User.email == body.email)
)
```

No raw SQL strings with user input are used anywhere in the codebase. `text()` expressions are avoided.

---

## 11. Security-Critical Dependency Versions

| Package | Pinned Version | Reason |
|---------|---------------|--------|
| `bcrypt` | `==4.0.1` | v5.x breaks passlib 1.7.4 compatibility |
| `passlib[bcrypt]` | `==1.7.4` | Stable, widely audited |
| `python-jose[cryptography]` | `>=3.3.0` | JWT signing/verification |
| `pydantic` | `>=2.0` | v2 required for `model_config`, `ConfigDict` |
| `sqlalchemy` | `>=2.0` | Async support, modern ORM |

---

## 12. Production Security Checklist

Before deploying to production:

- [ ] `SECRET_KEY` set to a cryptographically random 32+ byte value
- [ ] `DEBUG` / `APP_ENV` set to `production`
- [ ] `DATABASE_URL` points to PostgreSQL (not SQLite)
- [ ] HTTPS enforced at reverse proxy (Nginx/Caddy)
- [ ] CORS `allow_origins` restricted to your domain
- [ ] `OPENAI_API_KEY` stored in secrets manager, not .env file
- [ ] Rate limiting values tuned for production traffic
- [ ] Log aggregation configured (ship structlog output to Splunk/CloudWatch)
- [ ] Database connection uses TLS (`sslmode=require`)
- [ ] Auth event table backed up regularly
- [ ] `ACCESS_TOKEN_EXPIRE_MINUTES` reviewed (default 60)
- [ ] Admin user password changed from seed default
- [ ] `.env` files excluded from container images

---

## 13. Incident Response

### If SECRET_KEY is Exposed

1. Immediately rotate `SECRET_KEY` to a new random value
2. All existing JWTs are instantly invalidated (no revocation needed)
3. All users must re-authenticate
4. Audit `auth_events` table for suspicious login activity

### If Database Credentials are Exposed

1. Rotate database password immediately
2. Update `DATABASE_URL` in environment
3. Restart all backend instances
4. Review database access logs for unauthorized queries

### If Admin Account is Compromised

1. Deactivate the account via direct DB update: `UPDATE users SET is_active = false WHERE email = '...'`
2. Create a new admin account
3. Review all recent actions by that user (audit logs, policy changes)

---

## 14. Known Security Considerations

### JWT Tokens in localStorage

Access tokens are stored in `localStorage` in the frontend. This is a known tradeoff:

- **Risk:** XSS attacks can read localStorage. If the app has an XSS vulnerability, tokens can be stolen.
- **Mitigation in this implementation:** Short-lived access tokens (1 hour), token rotation on refresh, all pages behind authentication.
- **Production recommendation:** Migrate to `httpOnly` cookies for token storage to fully mitigate XSS token theft.

### SQLite in Development

The local dev setup uses SQLite (`aiosqlite`). SQLite has no network-level access control — anyone with filesystem access to the `.db` file can read all data.

- Never use SQLite in production.
- The `.db` file is excluded from git.

### Seed Data Passwords

Default seed users have known passwords (`Admin@12345`, etc.). These exist only for demo purposes. Any production deployment must use unique credentials and disable or delete seed accounts.
