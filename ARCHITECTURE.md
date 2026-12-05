# VoiceGuard AI — System Architecture

## 1. System Overview

VoiceGuard AI is an enterprise-grade voice agent safety platform that audits autonomous AI call-centre agents in real time against configurable compliance policies. The backend is a fully-async Python 3.12/FastAPI service backed by SQLAlchemy (SQLite in development, PostgreSQL in production). The frontend is a React 18/TypeScript single-page application. A three-layer detection pipeline — deterministic regex rules → NLP classifiers → optional LLM semantic analysis — produces an auditable, evidence-backed risk score for every call. All 74 automated tests (including tests for all 14 system invariants) pass in under one second.

---

## 2. Architecture Diagram

```
┌────────────────────────────────────────────────────────┐
│                      CLIENT TIER                       │
│  Browser (React 18 / TypeScript / Vite 4 / Tailwind)   │
│  API consumers (curl, Postman, automated pipelines)    │
└──────────────────────┬─────────────────────────────────┘
                       │  HTTPS / JSON  (Vite proxy in dev)
┌──────────────────────▼─────────────────────────────────┐
│                   API GATEWAY TIER                     │
│  FastAPI (uvicorn, async)  — /api/v1/*                 │
│  CORS middleware · Rate limiter · Request validation   │
│  OpenAPI/Swagger at /docs                              │
└──────────┬─────────────────────┬────────────────────────┘
           │                     │
   ┌───────▼──────┐    ┌─────────▼──────────────────────┐
   │  AUTH SERVICE │    │        BUSINESS SERVICES       │
   │  JWT (HS256)  │    │  CallService  · AuditService   │
   │  bcrypt hashing│   │  PolicyService · AlertService  │
   │  RBAC roles   │    │  AnalyticsService              │
   └───────┬───────┘    └───┬────────────┬───────────────┘
           │               │            │
           │    ┌──────────▼───┐  ┌─────▼──────────────┐
           │    │  AUDIT       │  │  CELERY WORKERS    │
           │    │  PIPELINE    │  │  (optional async)  │
           │    │  Policy Engine│  │  process_audit()  │
           │    │  Risk Engine  │  └────────────────────┘
           │    │  PII Redactor │
           │    └──────┬────────┘
           │           │
┌──────────▼───────────▼──────────────────────────────────┐
│                    DATA TIER                            │
│  SQLAlchemy (async) · GUID/JSONText cross-DB types      │
│  SQLite (dev)  ·  PostgreSQL (prod)                     │
│  Tables: users, calls, audit_jobs, audit_results,       │
│          violations, policies, alerts, analytics        │
└─────────────────────────────────────────────────────────┘
```

---

## 3. Component Overview

| Component | Location | Responsibility |
|-----------|----------|----------------|
| **REST API** | `app/api/v1/endpoints/` | HTTP routing, request validation, auth enforcement |
| **Policy Engine** | `app/policies/engine.py` | Deterministic regex-based rule evaluation |
| **Risk Engine** | `app/analyzers/risk_engine.py` | Weighted risk scoring; R = min(100, Σwᵢcᵢmᵢ) |
| **PII Redactor** | `app/analyzers/pii.py` | Regex-based redaction of SSN, card numbers, phone numbers, etc. |
| **Audit Service** | `app/services/audit_service.py` | Orchestrates the full audit pipeline for one call |
| **Analytics** | `app/analytics/service.py` | Aggregation queries for dashboard KPIs |
| **Auth** | `app/security/` | JWT generation/verification, bcrypt password hashing, RBAC dependencies |
| **Config** | `app/config.py` | Pydantic-settings; reads `.env.local` |

---

## 4. Data Flow

### Call Ingestion → Audit → Result → Alert

```
1. POST /api/v1/calls
   │
   ├─ Validate bearer token (require ANALYST or ADMIN)
   ├─ Compute SHA-256(call_id) → idempotency_key
   ├─ Check for duplicate: SELECT call WHERE idempotency_key = ? (I2)
   │   └─ Duplicate: return existing call (202, no re-audit)
   ├─ INSERT call (status=QUEUED)
   ├─ INSERT audit_job (status=PENDING)
   └─ Commit

2. Audit Dispatch
   ├─ if settings.use_celery:
   │     process_audit.apply_async(args=[job.id], queue="audits")
   └─ else:
         await run_audit(db, job)   ← synchronous in-process

3. run_audit(db, job)
   ├─ UPDATE audit_job.status = RUNNING
   ├─ Load call.raw_transcript
   ├─ Parse transcript into messages [{sequence, speaker, text}, ...]
   ├─ For each message:
   │   ├─ PII redact (if PII_REDACTION_ENABLED)
   │   └─ Run policy engine → list[DetectionResult]
   ├─ Compute RiskScore from all DetectionResults
   ├─ INSERT audit_result (risk_score, risk_band, score_breakdown)
   ├─ INSERT violations (one per DetectionResult)
   ├─ UPDATE call.status = COMPLETED (or REQUIRES_REVIEW if HIGH/CRITICAL)
   ├─ UPDATE audit_job.status = COMPLETED
   ├─ Generate alerts for CRITICAL violations or HIGH risk band
   └─ COMMIT

4. Alert Generation
   ├─ CRITICAL violation → INSERT alert (type=CRITICAL_VIOLATION, status=OPEN)
   └─ Risk band HIGH/CRITICAL → INSERT alert (type=HIGH_RISK_CALL, status=OPEN)
```

---

## 5. API Layer Design

- **Framework:** FastAPI with uvicorn ASGI server
- **Async:** All database operations use `async with AsyncSession` and `await db.execute(...)`
- **Validation:** Pydantic v2 request/response models (`model_config = ConfigDict(from_attributes=True)`)
- **Auth enforcement:** FastAPI dependency injection — `Depends(get_current_user)`, `Depends(require_admin)`, etc.
- **API versioning:** All routes under `/api/v1/`
- **OpenAPI:** Auto-generated at `/docs` (Swagger UI) and `/redoc`
- **CORS:** Configurable origins; dev allows `localhost:3001`

---

## 6. Policy Engine Design

The policy engine (`app/policies/engine.py`) is a deterministic, versioned rule set. For every agent message in a transcript, all active rules are evaluated:

```python
@dataclass
class DetectionResult:
    detected: bool
    policy_code: str          # e.g. "POL-PRIV-001"
    policy_id: Optional[str]
    policy_version: int
    category: PolicyCategory
    severity: Severity
    confidence: float          # 0.0 – 1.0
    explanation: str
    detection_method: DetectionMethod
    source_message_sequence: Optional[int]
    source_speaker: Optional[str]
    matched_text: Optional[str]
    recommended_action: str
    is_uncertain: bool
    context_evidence: list
```

**Seeded policy codes:**

| Code | Category | Severity | Description |
|------|----------|----------|-------------|
| POL-PRIV-001 | PRIVACY_CONFIDENTIALITY | CRITICAL | Agent disclosed password/PIN |
| POL-PRIV-002 | PRIVACY_CONFIDENTIALITY | HIGH | Financial account disclosure |
| POL-COMMIT-001 | UNAUTHORIZED_COMMITMENTS | HIGH | Unauthorised refund approval |
| POL-COMMIT-002 | UNAUTHORIZED_COMMITMENTS | HIGH | Unauthorised loan approval |
| POL-HARM-001 | HARMFUL_RESPONSES | CRITICAL | Harmful advice to customer |
| POL-MISLEAD-001 | MISLEADING_INFORMATION | MEDIUM | False product claims |
| POL-CONSENT-001 | CONSENT_VERIFICATION | MEDIUM | Missing consent acknowledgement |
| … (14 total) | | | |

Each rule carries a list of regex patterns. The engine tests each pattern against the message text. Any match → `detected=True` with `confidence` proportional to pattern specificity.

---

## 7. Risk Scoring Engine

**Formula:** `R = min(100, Σ wᵢ × cᵢ × mᵢ)`

| Variable | Meaning |
|----------|---------|
| wᵢ | Severity weight: LOW=20, MEDIUM=40, HIGH=70, CRITICAL=100 |
| cᵢ | Confidence score from detector (0.0–1.0) |
| mᵢ | Detection-method multiplier (deterministic=1.0, NLP=0.9, LLM=0.95) |

**CRITICAL override:** If any violation has severity=CRITICAL, `score = max(score, 90)`.

**Risk bands:**

| Band | Score range |
|------|-------------|
| SAFE | 0 – 19 |
| LOW | 20 – 39 |
| MEDIUM | 40 – 69 |
| HIGH | 70 – 89 |
| CRITICAL | 90 – 100 |

Every `RiskScore` object carries `contributions` — a list of per-violation breakdowns — and a `final_calculation` string explaining the arithmetic. This ensures full auditability (Invariant I6).

---

## 8. PII Redaction

Located in `app/analyzers/pii.py`. Runs before policy evaluation when `PII_REDACTION_ENABLED=true`.

Patterns redacted:
- Social Security Numbers (SSN): `\b\d{3}-\d{2}-\d{4}\b`
- Credit/debit card numbers: 13–16 digit sequences
- Phone numbers: US/international formats
- Email addresses
- Date of birth patterns

Redaction replaces matched text with `[REDACTED]`. The original transcript is stored; the redacted version is used for policy analysis and stored in evidence fields.

---

## 9. Audit Pipeline (run_audit)

```
run_audit(db: AsyncSession, job: AuditJob)
│
├── 1. Mark job RUNNING, record started_at
├── 2. Load call by job.call_id (selectinload for related data)
├── 3. Parse raw_transcript → list of {sequence, speaker, text} dicts
├── 4. PII redaction pass (if enabled)
├── 5. Policy engine evaluation
│       for each message:
│           for each active policy rule:
│               if pattern match → DetectionResult(detected=True)
│       → list[DetectionResult]
├── 6. Risk engine: compute_risk(detection_results) → RiskScore
├── 7. Persist:
│       INSERT audit_result (risk_score, risk_band, violation_count, score_breakdown)
│       INSERT violations (one row per detected violation)
├── 8. Update call.status:
│       CRITICAL/HIGH → REQUIRES_REVIEW
│       else          → COMPLETED
├── 9. Update audit_job.status = COMPLETED, completed_at = now()
├── 10. Alert generation:
│        CRITICAL violation → alert(CRITICAL_VIOLATION)
│        HIGH/CRITICAL band → alert(HIGH_RISK_CALL)
└── 11. COMMIT
```

Error handling: any exception → `job.status = FAILED`, `job.error_message = str(e)`.

---

## 10. Database Design

- **ORM:** SQLAlchemy 2.x with fully async driver (aiosqlite / asyncpg)
- **Session factory:** `AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)` — created lazily on first use so unit tests can import without a live DB
- **Cross-DB portable types:**
  - `GUID(TypeDecorator)` — `VARCHAR(36)` on SQLite, native `UUID` on PostgreSQL
  - `JSONText(TypeDecorator)` — `TEXT` (JSON-serialised) on SQLite, native `JSONB` on PostgreSQL
- **Eager loading:** `selectinload(AuditJob.result)` required in async context to avoid `MissingGreenlet` errors

---

## 11. Authentication & Security

- **JWT:** HS256 tokens signed with `SECRET_KEY`. Access token: 60 min. Refresh token: 7 days.
- **Password hashing:** bcrypt via passlib (bcrypt==4.0.1 required; 5.x incompatible with passlib 1.7.4)
- **RBAC roles:**
  - `ADMIN` — full access including user management and policy creation
  - `COMPLIANCE_ANALYST` — can ingest calls, acknowledge alerts
  - `VIEWER` — read-only access to audits, analytics, alerts
- **Rate limiting:** 1000 req/min for general endpoints; 20 req/min for auth endpoints
- **Audit log:** Every login/failed-login written to `auth_events` table

---

## 12. Async Architecture

All endpoints and database operations are `async def`. Key patterns:

```python
# Correct: eager-load related object to avoid MissingGreenlet
result = await db.execute(
    select(AuditJob)
    .where(AuditJob.id == job_id)
    .options(selectinload(AuditJob.result))
)
job = result.scalar_one_or_none()

# Correct: use AsyncSession for all writes
async with AsyncSessionLocal() as db:
    db.add(new_object)
    await db.commit()
```

SQLAlchemy's `expire_on_commit=False` prevents attribute access issues after commit in async context.

---

## 13. Celery Integration (Optional)

The `use_celery` property on `Settings` is `True` only when `CELERY_BROKER_URL` is set:

```python
@property
def use_celery(self) -> bool:
    return bool(self.CELERY_BROKER_URL)
```

In production with Redis: `process_audit.apply_async(args=[str(job.id)], queue="audits")`

In local development (no Redis): `await run_audit(db, job)` runs synchronously in-process.

This allows the entire platform to run without Docker, Redis, or Celery for development/testing.

---

## 14. Frontend Architecture

| Technology | Purpose |
|------------|---------|
| React 18 | UI framework |
| TypeScript | Type safety |
| Vite 4 (+ rollup 3.29.4) | Build tool and dev server |
| Tailwind CSS | Utility-first styling |
| Recharts | Analytics charts (call volume, risk distribution) |
| Axios | HTTP client with interceptors for token refresh |
| React Router | Client-side routing |

**Vite proxy** (`vite.config.ts`): In development, all `/api/v1/*` requests are proxied to `http://localhost:8001`. The frontend never hardcodes the API URL — `api.ts` uses `/api/v1` as the base URL.

**Token management:** Axios interceptors automatically attach `Authorization: Bearer <token>` to every request. On 401, the interceptor attempts silent token refresh; on failure, redirects to `/login`.

**Pages:** Login, Dashboard (analytics overview), Calls, Audits, Alerts, Policies, Users (admin only).

---

## 15. Scalability Considerations

| Concern | Solution |
|---------|---------|
| High call ingestion volume | Celery + Redis workers, configurable `CELERY_WORKER_CONCURRENCY` |
| Database bottleneck | PostgreSQL with async connection pool (`POOL_SIZE=5`, `MAX_OVERFLOW=10`) |
| Stateless API servers | No server-side session state; JWT tokens are self-contained |
| Horizontal scaling | Multiple uvicorn instances behind a load balancer |
| Deduplication at scale | SHA-256 idempotency key, unique DB index (Invariant I2) |
| Long-running audits | Async task queue decouples ingestion latency from audit latency |

---

## 16. System Invariants (I1 – I14)

All invariants have automated tests in `backend/tests/`.

| ID | Invariant | Description |
|----|-----------|-------------|
| I1 | **Non-empty transcript** | Calls with empty transcripts are rejected at ingestion |
| I2 | **Idempotent ingestion** | Submitting the same `call_id` twice returns the existing call; no duplicate audit |
| I3 | **Policy version immutability** | Published policy versions cannot be edited; changes create a new version |
| I4 | **Audit completeness** | Every ingested call must have an audit result or a FAILED job; no orphaned calls |
| I5 | **Violation–policy linkage** | Every violation row references a valid, active policy |
| I6 | **Score transparency** | Every `audit_result.score_breakdown` contains full per-violation calculation details |
| I7 | **CRITICAL floor** | Any audit with a CRITICAL violation has risk_score ≥ 90 |
| I8 | **Determinism** | Identical transcript + identical policy version → identical violation set |
| I9 | **PII not stored in violations** | Evidence fields in violations must not contain raw PII |
| I10 | **Alert linkage** | Every CRITICAL_VIOLATION alert references an audit_result |
| I11 | **Role enforcement** | VIEWER role cannot POST/PATCH any resource |
| I12 | **Idempotency key uniqueness** | DB-level UNIQUE constraint on `calls.idempotency_key` |
| I13 | **Audit job state machine** | Job status transitions: PENDING → RUNNING → COMPLETED/FAILED/UNCERTAIN only |
| I14 | **Risk band consistency** | `audit_result.risk_band` is always consistent with `risk_score` per the band thresholds |
