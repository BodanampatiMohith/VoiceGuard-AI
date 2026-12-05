# VoiceGuard AI — Deployment Guide

## Overview

VoiceGuard supports three deployment modes:

| Mode | Stack | Use Case |
|------|-------|----------|
| **Local Dev** | SQLite + sync audits | Development, testing, demo |
| **Docker** | PostgreSQL + Redis + Celery | Staging, team evaluation |
| **Production** | Managed PostgreSQL + Redis + reverse proxy | Live workloads |

---

## Prerequisites

| Component | Minimum Version | Notes |
|-----------|----------------|-------|
| Python | 3.12+ | Required for async type hints |
| Node.js | 18+ | LTS recommended |
| npm | 9+ | Included with Node 18 |
| PostgreSQL | 14+ | Production only |
| Redis | 7+ | Optional; enables Celery workers |
| Docker | 24+ | Docker deployment only |
| Docker Compose | 2.x | Docker deployment only |

---

## 1. Local Development (Without Docker)

This is the fastest way to run VoiceGuard. No external services required.

### Windows (One-Click)

```bat
start_local.bat
```

This script: installs dependencies → initialises the SQLite database → seeds demo data → runs pending audits → starts backend (port 8001) → starts frontend (port 3001).

### Windows / Unix (Manual)

**Terminal 1 — Backend**

```bash
# Set env file
export ENV_FILE=.env.local          # Linux/macOS
set ENV_FILE=.env.local             # Windows cmd

# Install Python dependencies
pip install -r backend/requirements-local.txt

# Initialise database (creates tables in voiceguard_local.db)
python -I backend/scripts/init_db.py

# Seed demo data (14 policies, 3 users, 10 sample calls)
python -I backend/scripts/seed_data.py

# Run any PENDING audit jobs created during seed
python -I backend/scripts/process_pending.py

# Start backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload --app-dir backend
```

**Terminal 2 — Frontend**

```bash
cd frontend
npm install
npm run dev -- --port 3001
```

### Access

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3001 |
| Backend API | http://localhost:8001 |
| Swagger Docs | http://localhost:8001/docs |
| ReDoc | http://localhost:8001/redoc |

### Demo Credentials

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@voiceguard.demo | Admin@12345 |
| Analyst | analyst@voiceguard.demo | Analyst@12345 |
| Viewer | viewer@voiceguard.demo | Viewer@12345 |

---

## 2. Docker Deployment

### Setup

```bash
# 1. Copy and configure environment
cp .env.example .env
# Edit .env — set SECRET_KEY, DATABASE_URL, etc. (see section 6)

# 2. Build and start all services
docker-compose up --build

# 3. (First run only) Seed demo data
docker-compose exec backend python -I scripts/seed_data.py
docker-compose exec backend python -I scripts/process_pending.py
```

### Access

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| Swagger Docs | http://localhost:8000/docs |

### Stop

```bash
docker-compose down          # stop containers
docker-compose down -v       # stop + remove volumes (deletes DB data)
```

---

## 3. Production Deployment Checklist

### Security

- [ ] Generate a unique `SECRET_KEY`: `python -c "import secrets; print(secrets.token_urlsafe(32))"`
- [ ] Set `APP_ENV=production`
- [ ] Use managed PostgreSQL (never expose port 5432 publicly)
- [ ] Use TLS/HTTPS (terminate at nginx or load balancer)
- [ ] Rotate JWT secrets on schedule
- [ ] Set `RATE_LIMIT_AUTH_PER_MINUTE=20` or lower
- [ ] Enable structured logging and ship to a SIEM

### Database

- [ ] Use `DATABASE_URL=postgresql+asyncpg://...` (never sqlite in production)
- [ ] Run `init_db.py` once on first deploy
- [ ] Set `DATABASE_POOL_SIZE=10`, `DATABASE_MAX_OVERFLOW=20` for production
- [ ] Enable automated backups on managed PostgreSQL

### Secrets

- [ ] Never commit `.env` to version control
- [ ] Use a secrets manager (AWS Secrets Manager, HashiCorp Vault, etc.)
- [ ] Rotate `OPENAI_API_KEY` if LLM is enabled

### Workers

- [ ] Set `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` (Redis URLs)
- [ ] Run at least 2 Celery worker replicas for redundancy
- [ ] Set `CELERY_WORKER_CONCURRENCY=4` (or match CPU count)

---

## 4. Environment Variables Reference

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `APP_ENV` | `development` | No | Environment name (`development`, `production`) |
| `SECRET_KEY` | auto-generated | **Yes** | JWT signing key — must be fixed in production |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | No | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | No | Refresh token lifetime |
| `DATABASE_URL` | `sqlite+aiosqlite:///./voiceguard_local.db` | **Yes** | SQLAlchemy async database URL |
| `DATABASE_POOL_SIZE` | `5` | No | SQLAlchemy connection pool size |
| `DATABASE_MAX_OVERFLOW` | `10` | No | Max connections above pool size |
| `REDIS_URL` | `None` | No | Redis URL (required if using Celery) |
| `CELERY_BROKER_URL` | `None` | No | Celery broker (setting this enables Celery) |
| `CELERY_RESULT_BACKEND` | `None` | No | Celery result backend |
| `OPENAI_API_KEY` | `None` | No | Required only if `LLM_PROVIDER=openai` |
| `LLM_PROVIDER` | `none` | No | `none` or `openai` |
| `LLM_MODEL` | `gpt-4o-mini` | No | Model name for LLM analysis layer |
| `LLM_TIMEOUT_SECONDS` | `10` | No | LLM API call timeout |
| `RATE_LIMIT_CALLS_PER_MINUTE` | `1000` | No | Per-IP rate limit for call ingestion |
| `RATE_LIMIT_AUTH_PER_MINUTE` | `20` | No | Per-IP rate limit for auth endpoints |
| `PII_REDACTION_ENABLED` | `true` | No | Redact PII before storing transcripts |
| `CELERY_WORKER_CONCURRENCY` | `4` | No | Concurrent tasks per Celery worker |
| `AUDIT_QUEUE` | `audits` | No | Celery queue name for audit tasks |
| `ALERT_QUEUE` | `alerts` | No | Celery queue name for alert tasks |
| `LOG_LEVEL` | `INFO` | No | Logging level |
| `RISK_WEIGHT_LOW` | `20.0` | No | Risk score weight for LOW severity |
| `RISK_WEIGHT_MEDIUM` | `40.0` | No | Risk score weight for MEDIUM severity |
| `RISK_WEIGHT_HIGH` | `70.0` | No | Risk score weight for HIGH severity |
| `RISK_WEIGHT_CRITICAL` | `100.0` | No | Risk score weight for CRITICAL severity |
| `RISK_BAND_SAFE_MAX` | `19.0` | No | Upper bound for SAFE risk band |
| `RISK_BAND_LOW_MAX` | `39.0` | No | Upper bound for LOW risk band |
| `RISK_BAND_MEDIUM_MAX` | `69.0` | No | Upper bound for MEDIUM risk band |
| `RISK_BAND_HIGH_MAX` | `89.0` | No | Upper bound for HIGH risk band (above = CRITICAL) |

---

## 5. Database Setup

### Initialise (create tables)

```bash
python -I backend/scripts/init_db.py
```

### Seed Demo Data

```bash
python -I backend/scripts/seed_data.py
```

Seeds: 3 users, 14 compliance policies, 10 sample calls with varying risk levels.

### Process Pending Audits

```bash
python -I backend/scripts/process_pending.py
```

Runs any PENDING AuditJob records synchronously (useful after seeding or recovery).

### Alembic Migrations

Alembic is configured for schema migrations:

```bash
# Generate a new migration
cd backend
alembic revision --autogenerate -m "describe your change"

# Apply pending migrations
alembic upgrade head

# Roll back one step
alembic downgrade -1
```

---

## 6. Celery Workers

Celery is optional. When `CELERY_BROKER_URL` is set, audit tasks are queued asynchronously; otherwise they run synchronously in-process.

### Start Workers

```bash
# Audit worker
celery -A app.workers.celery_app worker -Q audits -c 4 --loglevel=info

# Alert worker (optional separate worker)
celery -A app.workers.celery_app worker -Q alerts -c 2 --loglevel=info

# Monitor with Flower
pip install flower
celery -A app.workers.celery_app flower --port=5555
```

### Scaling

| Load | Workers | Concurrency | Parallel Audits |
|------|---------|-------------|----------------|
| 1K/day | 1 | 4 | 4 |
| 10K/day | 2 | 4 | 8 |
| 100K/day | 4 | 4 | 16 |
| 1M/day | 10 | 8 | 80 |

---

## 7. Frontend Build

### Development Server

```bash
cd frontend
npm install
npm run dev -- --port 3001
```

### Production Build

```bash
cd frontend
npm run build
# Output: frontend/dist/
```

### Serving Static Files

Point nginx to `frontend/dist/` as the document root (see section 8). For SPA routing, all 404s must rewrite to `index.html`.

---

## 8. Reverse Proxy (nginx)

```nginx
server {
    listen 443 ssl http2;
    server_name voiceguard.example.com;

    ssl_certificate     /etc/letsencrypt/live/voiceguard.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/voiceguard.example.com/privkey.pem;

    # Serve React SPA
    root /srv/voiceguard/frontend/dist;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    # Proxy API requests
    location /api/ {
        proxy_pass         http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header   Host $host;
        proxy_set_header   X-Real-IP $remote_addr;
        proxy_set_header   X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
        proxy_read_timeout 30s;
    }
}

# Redirect HTTP → HTTPS
server {
    listen 80;
    server_name voiceguard.example.com;
    return 301 https://$host$request_uri;
}
```

---

## 9. Health Checks

| Endpoint | Expected | Use |
|----------|----------|-----|
| `GET /health` | `{"status": "ok"}` | Load balancer liveness probe |
| `GET /api/v1/analytics/overview` | 200 with JSON | Deep health (DB reachable) |

For Kubernetes:

```yaml
livenessProbe:
  httpGet:
    path: /health
    port: 8000
  initialDelaySeconds: 10
  periodSeconds: 30

readinessProbe:
  httpGet:
    path: /api/v1/analytics/overview
    port: 8000
  initialDelaySeconds: 15
  periodSeconds: 10
```

---

## 10. Troubleshooting

### `ModuleNotFoundError: No module named 'asyncpg'`

You have a PostgreSQL DATABASE_URL but asyncpg is not installed. Use `requirements-local.txt` for local dev (uses aiosqlite), or install `asyncpg` for PostgreSQL:

```bash
pip install asyncpg
```

### `Error: Cannot find module '@rollup/rollup-win32-x64-msvc'`

This happens on Windows when rollup 4.x tries to load a native `.node` binary. The project pins rollup to 3.29.4 and Vite to 4.x. If you see this after `npm install`, delete `node_modules` and reinstall:

```bash
cd frontend
rmdir /s node_modules
npm install
```

### `UnicodeEncodeError` in scripts on Windows

The init/seed scripts use ASCII-only output. If you see this in custom scripts, set the console code page:

```bat
chcp 65001
```

### Backend not reflecting code changes

If `--reload` is active but changes aren't reflected, stale uvicorn processes may be running on the same port. Switch ports:

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8002 --reload --app-dir backend
```

### `MissingGreenlet` on audit status endpoint

This means SQLAlchemy tried to lazy-load a relationship outside an async context. All relationship loads must use `selectinload()` or `joinedload()`. The status endpoint uses `selectinload(AuditJob.result)`.

### Database locked (SQLite)

SQLite allows only one writer at a time. Under concurrent test load, you may see `database is locked`. For concurrent workloads, switch to PostgreSQL.

---

## 11. Performance Tuning

### Connection Pool

```
DATABASE_POOL_SIZE=10        # Base connections kept open
DATABASE_MAX_OVERFLOW=20     # Extra connections allowed under burst load
```

Total max connections = `POOL_SIZE + MAX_OVERFLOW = 30`. Ensure PostgreSQL's `max_connections` is set higher (default 100 is fine).

### Uvicorn Workers

```bash
# Multi-process production mode (not --reload)
python -m uvicorn app.main:app \
    --host 0.0.0.0 \
    --port 8000 \
    --workers 4 \
    --worker-class uvicorn.workers.UvicornWorker
```

Rule of thumb: `workers = 2 × CPU_cores + 1`.

### Celery Concurrency

Set `CELERY_WORKER_CONCURRENCY` to match your CPU count. For I/O-bound audit work (DB reads + optional LLM), concurrency of 8–16 per worker is reasonable even on a 4-core machine.
