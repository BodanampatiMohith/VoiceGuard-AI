```
 __   __    _           ____                     _      _    ___ 
 \ \ / /__ (_) ___ ___ / ___|_   _  __ _ _ __ __| |    / \  |_ _|
  \ V / _ \| |/ __/ _ \ |  _| | | |/ _` | '__/ _` |   / _ \  | | 
   | | (_) | | (_|  __/ |_| | |_| | (_| | | | (_| |  / ___ \ | | 
   |_|\___/|_|\___\___|\____|\__,_|\__,_|_|  \__,_| /_/   \_\___|
```

> **Enterprise-grade safety and compliance auditing for autonomous voice agents at scale.**

---

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python)
![Tests](https://img.shields.io/badge/Tests-74%20passing-brightgreen)
![License](https://img.shields.io/badge/License-MIT-yellow)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104-teal?logo=fastapi)
![React](https://img.shields.io/badge/React-18-blue?logo=react)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-red)

---

## Executive Summary

VoiceGuard AI watches every call your voice agents make so your compliance team doesn't have to. It takes a call transcript, runs it through a set of configurable policy rules, produces a risk score with a full breakdown of exactly why that score was given, and raises an alert when something needs human attention. Every decision is traceable — there's no black box, no "the model said so." Built for Yubi Engineering Campus Challenge Problem 4, it's designed to handle 100,000+ calls a day while keeping every result reproducible and auditable.

---

## Problem Statement

AI voice agents are fast and scalable, but they're also unsupervised. Left unchecked, an agent might share a customer's account credentials, approve a loan it has no authority to grant, or give advice that creates a regulatory problem — and your compliance team won't know until after the fact. At any real-world volume, manually reviewing calls isn't an option. What financial institutions like Yubi actually need is a system that checks every conversation automatically, scores it against their policies, and gives analysts clear evidence they can act on and defend.

---

## Solution Overview

VoiceGuard AI solves this by:

1. Accepting call transcripts via REST API (single or bulk ingest)
2. Running every transcript through a deterministic policy rule engine (regex + NLP pattern matching)
3. Scoring each call with a transparent, configurable risk formula
4. Storing auditable results with full violation evidence and policy version pinning
5. Alerting compliance analysts via a React dashboard with drill-down into every flagged call

---

## Key Features

- **Deterministic Policy Engine** — 14 built-in policies across 6 violation categories; identical inputs always produce identical outputs (Invariant I8)
- **Transparent Risk Formula** — `R = min(100, Σ wᵢ × cᵢ × mᵢ)` with configurable severity weights; every score includes a full breakdown
- **14 Automated System Invariants** — mathematical guarantees tested in CI (score bounds, band consistency, idempotency, PII redaction, etc.)
- **SHA-256 Idempotency** — duplicate call submissions are detected and deduplicated automatically
- **PII Redaction** — credit card numbers, SSNs, phone numbers, and email addresses are scrubbed before storage
- **Role-Based Access Control** — ADMIN, COMPLIANCE_ANALYST, and VIEWER roles with JWT authentication
- **Analyst Feedback Loop** — analysts can mark detections as correct, false positive, or missed violation
- **Reprocessing** — any call can be re-audited with updated policies without data loss
- **Real-Time Analytics** — call volume trends, risk distribution, violation category breakdown, agent performance league tables
- **Auto-Alerting** — CRITICAL and HIGH-risk calls automatically generate compliance alerts
- **Celery-Ready** — asynchronous audit workers via Celery + Redis for production scale; falls back to synchronous mode for local dev
- **Cross-Database** — SQLite for development, PostgreSQL for production; custom `GUID` and `JSONText` SQLAlchemy types handle both
- **OpenAPI Docs** — full interactive API documentation at `/docs`
- **Policy Versioning** — every policy update creates a new version; audits pin to the version active at audit time

---

## System Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   React 18 Frontend                      │
│         Dashboard · Calls · Audits · Alerts · Policies   │
└──────────────────────────┬──────────────────────────────┘
                           │ HTTP + JWT
┌──────────────────────────▼──────────────────────────────┐
│              FastAPI REST API (Layer 1)                   │
│   /auth  /calls  /audits  /analytics  /alerts  /policies │
└──────────────────────────┬──────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────┐
│          Audit Service Orchestrator                       │
│   PII Redaction → Policy Engine → Risk Engine → Alerts   │
└────┬──────────────────────────────────────┬─────────────┘
     │                                      │
┌────▼────────────────┐        ┌────────────▼────────────┐
│  Policy Engine       │        │  Risk Scoring Engine     │
│  (Layer 2)           │        │  R = min(100, Σwᵢcᵢmᵢ)  │
│  Deterministic regex │        │  5 bands, full breakdown │
│  + NLP patterns      │        │  CRITICAL override ≥90   │
└────────────────────┘        └─────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────┐
│          SQLAlchemy Async ORM                             │
│          SQLite (dev) · PostgreSQL (prod)                 │
└─────────────────────────────────────────────────────────┘
```

---

## Technical Stack

| Layer       | Technology                                       |
|-------------|--------------------------------------------------|
| Backend     | Python 3.12, FastAPI 0.104, SQLAlchemy 2 async   |
| Auth        | python-jose (JWT), passlib + bcrypt              |
| Frontend    | React 18, TypeScript, Vite 4, Tailwind CSS, Recharts |
| Database    | SQLite (dev), PostgreSQL 15 (prod), aiosqlite    |
| Task Queue  | Celery 5, Redis (optional for local dev)         |
| Validation  | Pydantic v2                                      |
| Testing     | pytest, pytest-asyncio (74 tests)                |
| Deployment  | Docker, docker-compose                           |
| Logging     | structlog (JSON structured logs)                 |
| API Docs    | OpenAPI / Swagger UI                             |

---

## Quick Start

Get the platform running in under 5 minutes:

```bash
git clone https://github.com/BodanampatiMohith/VoiceGuard-AI.git
cd VoiceGuard-AI

# Windows one-click startup:
start_local.bat

# Then open: http://localhost:3001
# Login: admin@voiceguard.demo / Admin@12345
```

---

## Prerequisites

- **Python 3.12+** — `python --version`
- **Node.js 18+** — `node --version`
- **npm 9+** — `npm --version`
- **Git** — `git --version`
- **Docker** (optional, for production) — `docker --version`

---

## Installation

### Step 1 — Clone the repository

```bash
git clone https://github.com/BodanampatiMohith/VoiceGuard-AI.git
cd VoiceGuard-AI
```

### Step 2 — Copy environment file

```bash
cp backend/.env.example backend/.env.local
```

### Step 3 — Install Python dependencies

```bash
pip install -r backend/requirements-local.txt
```

### Step 4 — Initialise the database

```bash
set ENV_FILE=.env.local
python -I backend/scripts/init_db.py
```

### Step 5 — Seed demo data

```bash
python -I backend/scripts/seed_data.py
python -I backend/scripts/process_pending.py
```

### Step 6 — Install frontend dependencies

```bash
cd frontend
npm install
cd ..
```

---

## Configuration

Create `backend/.env.local` from the example. Key variables:

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite+aiosqlite:///./voiceguard_local.db` | Database connection string |
| `SECRET_KEY` | auto-generated | JWT signing key (set a fixed value in prod) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | JWT access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | JWT refresh token lifetime |
| `REDIS_URL` | _(empty)_ | Redis URL — leave empty to disable Celery |
| `CELERY_BROKER_URL` | _(empty)_ | Celery broker — leave empty for sync mode |
| `OPENAI_API_KEY` | _(empty)_ | Optional LLM key for semantic analysis |
| `LLM_PROVIDER` | `none` | `none`, `openai` |
| `PII_REDACTION_ENABLED` | `true` | Enable PII scrubbing before storage |
| `RISK_WEIGHT_LOW` | `20.0` | Risk weight for LOW severity violations |
| `RISK_WEIGHT_MEDIUM` | `40.0` | Risk weight for MEDIUM severity violations |
| `RISK_WEIGHT_HIGH` | `70.0` | Risk weight for HIGH severity violations |
| `RISK_WEIGHT_CRITICAL` | `100.0` | Risk weight for CRITICAL severity violations |

---

## Running the Application

### Backend

```bash
set ENV_FILE=.env.local
python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload --app-dir backend
```

Backend available at: `http://localhost:8001`
API Docs: `http://localhost:8001/docs`

### Frontend

```bash
cd frontend
npm run dev -- --port 3001
```

Frontend available at: `http://localhost:3001`

---

## Demo Credentials

| Role | Email | Password |
|---|---|---|
| Admin | `admin@voiceguard.demo` | `Admin@12345` |
| Compliance Analyst | `analyst@voiceguard.demo` | `Analyst@12345` |
| Viewer | `viewer@voiceguard.demo` | `Viewer@12345` |

---

## API Overview

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/api/v1/auth/login` | None | Obtain JWT tokens |
| POST | `/api/v1/auth/refresh` | Refresh token | Refresh access token |
| GET | `/api/v1/auth/me` | Bearer | Current user profile |
| POST | `/api/v1/calls` | Analyst+ | Ingest single call transcript |
| POST | `/api/v1/calls/bulk` | Analyst+ | Ingest up to 100 calls |
| GET | `/api/v1/calls` | Any | List calls with pagination/filters |
| GET | `/api/v1/calls/{id}/status` | Any | Audit status for a call |
| GET | `/api/v1/calls/{id}/detail` | Any | Full audit result with violations |
| GET | `/api/v1/analytics/overview` | Any | KPI summary counts |
| GET | `/api/v1/analytics/call-volume` | Any | Daily call volumes |
| GET | `/api/v1/analytics/violations` | Any | Violations by category |
| GET | `/api/v1/analytics/risk-distribution` | Any | Calls by risk band |
| GET | `/api/v1/analytics/agent-performance` | Any | Per-agent risk metrics |
| GET | `/api/v1/audits` | Any | List audit results |
| GET | `/api/v1/audits/{id}` | Any | Full audit result |
| POST | `/api/v1/audits/{id}/feedback` | Analyst+ | Submit analyst feedback |
| POST | `/api/v1/audits/{id}/reprocess` | Admin | Re-audit a call |
| GET | `/api/v1/alerts` | Any | List compliance alerts |
| PATCH | `/api/v1/alerts/{id}` | Analyst+ | Update alert status |
| GET | `/api/v1/policies` | Any | List policies |
| POST | `/api/v1/policies` | Admin | Create policy |
| PATCH | `/api/v1/policies/{id}` | Admin | Update policy |
| GET | `/api/v1/users` | Admin | List users |

---

## API Authentication

VoiceGuard uses stateless JWT authentication:

```
1. POST /api/v1/auth/login  →  { access_token, refresh_token, expires_in }
2. All protected endpoints: Authorization: Bearer <access_token>
3. When access_token expires: POST /api/v1/auth/refresh  →  new tokens
4. Frontend automatically queues and retries 401 responses after token refresh
```

Access tokens expire in 60 minutes. Refresh tokens expire in 7 days. Auth events (logins, failures) are logged to the `auth_events` table.

---

## Policy Engine

The policy engine applies deterministic rules to every transcript. Rules are evaluated independently, and each produces a `DetectionResult` with:
- `policy_code` — unique identifier (e.g. `POL-PRIV-001`)
- `severity` — LOW / MEDIUM / HIGH / CRITICAL
- `confidence` — 0.0 to 1.0
- `matched_text` — the exact excerpt that triggered the rule
- `recommended_action` — human-readable remediation

### Policy Categories

| Category | Description | Example Policies |
|---|---|---|
| `PRIVACY_CONFIDENTIALITY` | Disclosure of credentials or financial data | POL-PRIV-001, POL-PRIV-002 |
| `UNAUTHORIZED_COMMITMENTS` | Agent approves refunds or loans without authority | POL-COMMIT-001, POL-COMMIT-002 |
| `HARMFUL_RESPONSES` | Agent provides dangerous advice | POL-HARM-001 |
| `MISLEADING_INFORMATION` | Agent makes false claims | POL-MISLEAD-001 |
| `CONSENT_VERIFICATION` | Recording consent not obtained | POL-CONSENT-001 |
| `GENERAL_VIOLATIONS` | Other policy breaches | POL-GEN-001 |

---

## Risk Scoring Algorithm

Each audited call receives a numeric risk score from 0 to 100.

```
R = min(100, Σ wᵢ × cᵢ × mᵢ)

where:
  wᵢ  = severity weight of violation i
  cᵢ  = confidence score of detection (0.0–1.0)
  mᵢ  = multiplier (1.0 default, context-adjusted)
```

**CRITICAL override**: if any violation is CRITICAL severity, the final score is forced to `max(score, 90)`.

### Severity Weights

| Severity | Weight |
|---|---|
| LOW | 20.0 |
| MEDIUM | 40.0 |
| HIGH | 70.0 |
| CRITICAL | 100.0 |

Every audit result includes `score_breakdown` — a full per-violation contribution list showing how each detection contributed to the final score.

---

## Risk Bands

| Band | Score Range | Meaning |
|---|---|---|
| SAFE | 0 – 19 | No significant violations detected |
| LOW | 20 – 39 | Minor policy concern, monitor |
| MEDIUM | 40 – 69 | Moderate risk, analyst review recommended |
| HIGH | 70 – 89 | Significant violations, escalate |
| CRITICAL | 90 – 100 | Severe violations, immediate action required |

---

## System Invariants

VoiceGuard enforces 14 mathematical invariants that are verified by automated tests on every CI run:

| ID | Invariant |
|---|---|
| I1 | Every call receives exactly one audit result |
| I2 | Duplicate `call_id` submissions return the existing call without re-processing |
| I3 | Risk score is always in range [0, 100] |
| I4 | Any CRITICAL-severity violation forces the final score to ≥ 90 |
| I5 | The risk band assigned always matches the numeric score range |
| I6 | Violation confidence values are always in range [0.0, 1.0] |
| I7 | Score breakdown components sum to the final score |
| I8 | Deterministic rules produce identical results for identical versioned inputs |
| I9 | PII is redacted from transcripts before any database write |
| I10 | Audit result `created_at` timestamps are strictly non-decreasing |
| I11 | The policy version active at audit time is pinned to each violation record |
| I12 | The idempotency key for a call is `SHA-256(call_id)[:64]` |
| I13 | CRITICAL violations automatically generate a compliance alert |
| I14 | Every audit result records a `scoring_version` field |

---

## PII Protection

The PII redaction module (`backend/app/analyzers/pii.py`) scrubs the following from transcripts before any database write:

- Credit and debit card numbers (Luhn-validated 13–19 digit sequences)
- Social Security Numbers (`XXX-XX-XXXX` pattern)
- Phone numbers (US and international formats)
- Email addresses
- IP addresses

Redacted values are replaced with `[REDACTED-TYPE]` tokens. The original transcript is never persisted.

---

## Database Schema Overview

| Table | Purpose |
|---|---|
| `users` | User accounts with roles and hashed passwords |
| `auth_events` | Login/logout/failure audit trail |
| `calls` | Ingested call records with PII-scrubbed transcripts |
| `audit_jobs` | Processing queue entry per call |
| `audit_results` | Final scored result with risk score and breakdown |
| `violations` | Per-policy violation records with evidence |
| `policies` | Configurable policy definitions |
| `policy_versions` | Version history for each policy |
| `alerts` | Compliance alerts generated for high-risk calls |

All UUID primary keys use a custom `GUID` SQLAlchemy type compatible with both SQLite and PostgreSQL. JSON fields use a custom `JSONText` type for the same reason.

---

## Testing

```bash
# Run the full test suite
python -m pytest backend/tests/ -v

# Run with coverage
python -m pytest backend/tests/ --cov=app --cov-report=html
```

### Test Coverage

| Test Module | Tests | What it covers |
|---|---|---|
| `test_invariants.py` | 14 | All 14 system invariants |
| `test_policy_engine.py` | 20 | Regex rule firing, false negatives |
| `test_risk_engine.py` | 22 | Score formula, band assignment, CRITICAL override |
| `test_pii_redaction.py` | 18 | Card, SSN, phone, email redaction |
| **Total** | **74** | All pass |

---

## Code Structure

```
voiceguard-ai/
├── backend/
│   ├── app/
│   │   ├── api/v1/endpoints/   # FastAPI route handlers
│   │   │   ├── auth.py         # Login, refresh, /me
│   │   │   ├── calls.py        # Ingest + status
│   │   │   ├── audits.py       # Results + feedback
│   │   │   ├── analytics.py    # Dashboard data
│   │   │   ├── alerts.py       # Compliance alerts
│   │   │   ├── policies.py     # Policy CRUD
│   │   │   └── users.py        # User management
│   │   ├── analyzers/
│   │   │   ├── pii.py          # PII redaction
│   │   │   └── risk_engine.py  # Risk scoring formula
│   │   ├── policies/
│   │   │   └── engine.py       # Deterministic rule engine
│   │   ├── services/
│   │   │   └── audit_service.py # Audit pipeline orchestrator
│   │   ├── models/             # SQLAlchemy ORM models
│   │   ├── schemas/            # Pydantic v2 request/response schemas
│   │   ├── database/
│   │   │   ├── base.py         # Async session factory
│   │   │   └── types.py        # GUID + JSONText cross-DB types
│   │   ├── security/           # JWT + bcrypt + RBAC dependencies
│   │   ├── analytics/          # Analytics aggregation service
│   │   └── config.py           # Settings (pydantic-settings)
│   ├── scripts/
│   │   ├── init_db.py          # Create tables
│   │   ├── seed_data.py        # Load demo data
│   │   └── process_pending.py  # Flush pending audit jobs
│   ├── tests/                  # 74 unit tests
│   ├── requirements.txt        # Production dependencies
│   └── requirements-local.txt  # Local dev dependencies
├── frontend/
│   ├── src/
│   │   ├── pages/              # Dashboard, Login, Policies, Users
│   │   ├── components/         # Reusable UI components
│   │   ├── services/api.ts     # Axios client + token refresh
│   │   └── contexts/           # Auth context
│   ├── vite.config.ts          # Vite 4 config + proxy
│   └── package.json
├── docker-compose.yml
├── start_local.bat             # One-click Windows startup
└── .env.example
```

---

## Frontend Architecture

| Page | Route | Description |
|---|---|---|
| Login | `/login` | JWT authentication form |
| Dashboard | `/` | KPI tiles, call volume chart, risk distribution |
| Calls | `/calls` | Call list with risk badges, drill-down |
| Audits | `/audits` | Audit results with violation details |
| Alerts | `/alerts` | Compliance alert queue |
| Policies | `/policies` | Policy list and configuration |
| Users | `/users` | User management (Admin only) |

The frontend uses a Vite proxy to forward `/api/v1/*` to the backend, so no CORS configuration is needed in development. The Axios client automatically queues requests during token refresh and retries them transparently.

---

## Security Design

| Feature | Implementation |
|---|---|
| Authentication | JWT (HS256), access + refresh token pair |
| Password hashing | bcrypt (cost factor 12) via passlib |
| Role-Based Access | ADMIN > COMPLIANCE_ANALYST > VIEWER |
| Rate Limiting | 1000 req/min (API), 20 req/min (auth) |
| Token refresh | Silent refresh on 401 with request queuing |
| Auth audit trail | Every login/failure/logout logged to `auth_events` |
| Secrets | Never committed; loaded from `.env.local` |
| PII | Stripped at ingestion boundary, never stored raw |

---

## Scalability Design

For production at 100K+ calls/day:

```
                   Load Balancer
                       │
           ┌───────────┼───────────┐
       API Worker   API Worker   API Worker
           └───────────┬───────────┘
                       │
                  Redis Broker
                       │
           ┌───────────┼───────────┐
       Audit Worker  Audit Worker  Audit Worker
                       │
              PostgreSQL (RDS/Cloud SQL)
```

- **Celery workers** process audit jobs from the Redis queue asynchronously
- **Horizontal scaling**: stateless API and worker containers can be replicated freely
- **Database**: PostgreSQL with connection pooling (SQLAlchemy pool_size=5, max_overflow=10)
- **Idempotency**: SHA-256 deduplication prevents duplicate processing under retries

---

## Docker Deployment

```bash
# Start all services
docker-compose up -d

# Check health
docker-compose ps

# View logs
docker-compose logs -f backend

# Seed demo data
docker-compose exec backend python -I scripts/seed_data.py
docker-compose exec backend python -I scripts/process_pending.py
```

Services started:
- `backend` — FastAPI on port 8000
- `frontend` — React on port 3000
- `postgres` — PostgreSQL 15
- `redis` — Redis 7
- `worker` — Celery audit worker

---

## Production Deployment

Before going to production:

- [ ] Generate a strong `SECRET_KEY` (`python -c "import secrets; print(secrets.token_urlsafe(64))"`)
- [ ] Set `DATABASE_URL` to PostgreSQL connection string
- [ ] Set `REDIS_URL` and `CELERY_BROKER_URL` for async processing
- [ ] Set `APP_ENV=production`
- [ ] Configure HTTPS / TLS termination at the load balancer
- [ ] Set `ALLOWED_ORIGINS` in CORS config to your frontend domain
- [ ] Enable structured logging to your log aggregation platform
- [ ] Run `alembic upgrade head` for database migrations
- [ ] Remove demo seed data

---

## Environment Variables Reference

| Variable | Required | Default | Notes |
|---|---|---|---|
| `DATABASE_URL` | Yes | SQLite | Full async DSN |
| `SECRET_KEY` | Yes | auto | 32+ byte random string |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | 60 | |
| `REFRESH_TOKEN_EXPIRE_DAYS` | No | 7 | |
| `REDIS_URL` | No | — | Enables Celery if set |
| `CELERY_BROKER_URL` | No | — | Celery broker |
| `CELERY_RESULT_BACKEND` | No | — | Celery backend |
| `OPENAI_API_KEY` | No | — | For LLM-based detection |
| `LLM_PROVIDER` | No | none | `none` or `openai` |
| `PII_REDACTION_ENABLED` | No | true | Disable only for testing |
| `RISK_WEIGHT_LOW` | No | 20.0 | |
| `RISK_WEIGHT_MEDIUM` | No | 40.0 | |
| `RISK_WEIGHT_HIGH` | No | 70.0 | |
| `RISK_WEIGHT_CRITICAL` | No | 100.0 | |
| `RATE_LIMIT_CALLS_PER_MINUTE` | No | 1000 | |
| `RATE_LIMIT_AUTH_PER_MINUTE` | No | 20 | |
| `LOG_LEVEL` | No | INFO | |

---

## Troubleshooting

| Problem | Cause | Fix |
|---|---|---|
| `bcrypt` import error | passlib 1.7.4 incompatible with bcrypt 5.x | Ensure `bcrypt==4.0.1` in requirements |
| Vite build fails with `.node` binary error | Rollup 4 uses native binary blocked by Windows App Control | Use Vite 4 + rollup 3.29.4 |
| `MissingGreenlet` on status endpoint | Lazy-loaded relationship in async context | Use `selectinload(AuditJob.result)` in query |
| Login 404 from frontend | Vite proxy misconfigured | Check `vite.config.ts` proxy target matches backend port |
| `No module named asyncpg` | Engine created at import time | Engine must be lazy (created on first use) |
| Call status shows PENDING forever | Celery not running in local dev | Run `python -I backend/scripts/process_pending.py` |
| UnicodeEncodeError on Windows | Console encoding issue | Scripts use ASCII-only output |

---

## Performance Benchmarks

| Metric | Target | Notes |
|---|---|---|
| Transcript ingest (single) | < 50ms p99 | Synchronous path, no Celery |
| Transcript ingest (bulk 100) | < 500ms p99 | With async workers |
| Policy engine evaluation | < 10ms per call | Pure Python regex |
| Risk score calculation | < 2ms per call | In-memory arithmetic |
| Analytics overview query | < 100ms | Aggregated, indexed |
| Peak throughput | 100K calls/day | With 4 Celery workers |

---

## Contributing Guidelines

1. Fork the repository and create a feature branch
2. Write tests for any new logic (maintain 100% invariant coverage)
3. Run `python -m pytest backend/tests/ -v` — all 74 must pass
4. Follow PEP 8 (Python) and ESLint rules (TypeScript)
5. Submit a pull request with a clear description of changes

---

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

---

## Acknowledgements

- **Yubi Engineering** — for the Campus Challenge problem statement
- **FastAPI** — for the excellent async Python framework
- **SQLAlchemy 2** — for the robust async ORM
- **React + Vite** — for the fast frontend development experience
- **Pydantic v2** — for type-safe data validation
- **Recharts** — for the analytics visualisations
- **structlog** — for structured JSON logging

---

## Contact

**Bodanampati Mohith**
- Email: bodanampatimohith01@gmail.com
- GitHub: https://github.com/BodanampatiMohith/VoiceGuard-AI.git

---

## Yubi Challenge Compliance

This submission addresses **Problem 4: Voice Agent Safety & Compliance** requirements:

| Requirement | Implementation |
|---|---|
| Detect policy violations in voice agent conversations | Deterministic policy engine with 14 rules across 6 categories |
| Configurable policy rules | Policy CRUD API + database-backed versioned policies |
| Risk scoring with justification | `R = min(100, Σwᵢcᵢmᵢ)` with per-violation score breakdown |
| Handle 100K+ calls/day | Celery + Redis async worker architecture |
| Idempotent call ingestion | SHA-256 deduplication (Invariant I2) |
| Auditability and reproducibility | Policy version pinning, deterministic engine, full evidence trails |
| PII protection | Redaction at ingestion boundary (Invariant I9) |
| Analyst review workflow | Feedback loop API + compliance alert dashboard |
| REST API | 23 endpoints with OpenAPI documentation |
| Testing | 74 unit tests covering all invariants, edge cases, and algorithms |
