# VoiceGuard AI — Database Documentation

## 1. Overview

VoiceGuard uses **SQLite** in local development and **PostgreSQL** in production. The database layer is fully async (SQLAlchemy 2.x with `aiosqlite` / `asyncpg` drivers). A custom type system (`GUID`, `JSONText`) makes all models portable across both backends without code changes — the ORM produces the correct DDL for each engine automatically.

| Environment | Driver | URL format |
|-------------|--------|-----------|
| Development | aiosqlite | `sqlite+aiosqlite:///./voiceguard_local.db` |
| Production | asyncpg | `postgresql+asyncpg://user:pass@host:5432/voiceguard` |

---

## 2. Cross-DB Type System

Located in `backend/app/database/types.py`.

### GUID

Stores Python `uuid.UUID` values:
- **SQLite:** `VARCHAR(36)` (UUID as string `"550e8400-e29b-41d4-a716-446655440000"`)
- **PostgreSQL:** Native `UUID` column

```python
class GUID(TypeDecorator):
    impl = String(36)        # used on SQLite
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID())
        return dialect.type_descriptor(String(36))

    def process_bind_param(self, value, dialect):
        if value is None: return None
        return str(value)       # always stores as string on SQLite

    def process_result_value(self, value, dialect):
        if value is None: return None
        return uuid.UUID(value) if isinstance(value, str) else value
```

### JSONText

Stores Python `dict` / `list` values:
- **SQLite:** `TEXT` (JSON-serialised string)
- **PostgreSQL:** Native `JSONB` column (indexable, queryable)

```python
class JSONText(TypeDecorator):
    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(JSONB())
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value, dialect):
        if dialect.name == "postgresql": return value
        return json.dumps(value) if value is not None else None

    def process_result_value(self, value, dialect):
        if dialect.name == "postgresql": return value
        return json.loads(value) if isinstance(value, str) else value
```

---

## 3. Entity-Relationship Overview

```
users ──────────────────────────────────────────────────────┐
  │                                                          │
  │ (created_by FK)                                         │
  ▼                                                          │
policy_versions ◄── policies ◄──────── violations           │
                                           │                 │
                                           │ (result_id FK)  │
                                           ▼                 │
calls ──► audit_jobs ──► audit_results ───┘                  │
  │                           │                              │
  │                           │ (audit_result_id FK)         │
  │                           ▼                              │
  └──────────────────────► alerts ◄────────────────────────┘
                                        (acknowledged_by FK)

auth_events ──► users (user_id FK)

analytics_snapshots  (no FK — aggregate metrics only)
```

---

## 4. Table Definitions

---

### `users`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | GUID | PK | Internal UUID |
| email | VARCHAR(255) | UNIQUE, NOT NULL | Login email |
| username | VARCHAR(100) | UNIQUE, NOT NULL | Display name |
| hashed_password | TEXT | NOT NULL | bcrypt hash |
| full_name | VARCHAR(255) | nullable | Display full name |
| role | VARCHAR(30) | NOT NULL | ADMIN / COMPLIANCE_ANALYST / VIEWER |
| is_active | BOOLEAN | NOT NULL, default True | Account status |
| last_login | DATETIME | nullable | UTC timestamp of last login |
| created_at | DATETIME | NOT NULL, default now() | Account creation time |

---

### `auth_events`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | GUID | PK | Internal UUID |
| user_id | GUID | FK → users.id | Owning user |
| event_type | VARCHAR(50) | NOT NULL | "login" / "failed_login" / "logout" |
| ip_address | VARCHAR(45) | nullable | Client IP |
| user_agent | VARCHAR(500) | nullable | Browser/client user-agent |
| created_at | DATETIME | NOT NULL | Event timestamp |

---

### `calls`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | GUID | PK | Internal UUID |
| call_id | VARCHAR(255) | NOT NULL | External call identifier |
| agent_id | VARCHAR(255) | NOT NULL | AI agent identifier |
| customer_ref | VARCHAR(255) | nullable | Anonymised customer reference |
| call_timestamp | DATETIME | NOT NULL | When the call occurred |
| duration_seconds | INTEGER | nullable | Call duration in seconds |
| language | VARCHAR(10) | default "en" | BCP-47 language code |
| source | VARCHAR(100) | nullable | Originating system |
| raw_transcript | TEXT | NOT NULL | Full call transcript |
| metadata_ | JSONText | nullable | Arbitrary key-value pairs |
| idempotency_key | VARCHAR(64) | UNIQUE, NOT NULL | SHA-256(call_id) for dedup |
| payload_size_bytes | INTEGER | nullable | Byte size of transcript |
| status | VARCHAR(30) | NOT NULL | RECEIVED / QUEUED / PROCESSING / COMPLETED / FAILED / REQUIRES_REVIEW |
| created_at | DATETIME | NOT NULL | Ingestion timestamp |

---

### `audit_jobs`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | GUID | PK | Internal UUID |
| call_id | GUID | FK → calls.id, NOT NULL | Owning call |
| status | VARCHAR(30) | NOT NULL | PENDING / RUNNING / COMPLETED / FAILED / UNCERTAIN |
| audit_version | VARCHAR(20) | NOT NULL | Audit pipeline version |
| detector_version | VARCHAR(20) | NOT NULL | Policy engine version |
| started_at | DATETIME | nullable | When audit began |
| completed_at | DATETIME | nullable | When audit finished |
| error_message | TEXT | nullable | Error details if status=FAILED |
| created_at | DATETIME | NOT NULL | Job creation time |

---

### `audit_results`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | GUID | PK | Internal UUID |
| job_id | GUID | FK → audit_jobs.id, UNIQUE | One result per job |
| call_id | GUID | FK → calls.id, NOT NULL | Owning call |
| status | VARCHAR(30) | NOT NULL | Mirrors job status |
| risk_score | FLOAT | NOT NULL | 0.0 – 100.0 |
| risk_band | VARCHAR(20) | NOT NULL | SAFE / LOW / MEDIUM / HIGH / CRITICAL |
| has_critical_violation | BOOLEAN | NOT NULL | True if any CRITICAL violation exists |
| violation_count | INTEGER | NOT NULL | Total violations found |
| is_uncertain | BOOLEAN | NOT NULL | True if any detector was uncertain |
| summary | TEXT | nullable | Human-readable audit summary |
| score_breakdown | JSONText | NOT NULL | Full per-violation calculation |
| scoring_version | VARCHAR(20) | NOT NULL | Risk engine version |
| created_at | DATETIME | NOT NULL | Result creation time |

---

### `violations`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | GUID | PK | Internal UUID |
| result_id | GUID | FK → audit_results.id, NOT NULL | Owning audit result |
| policy_id | GUID | FK → policies.id, NOT NULL | Policy that was violated |
| policy_code | VARCHAR(50) | NOT NULL | Denormalised for fast lookup |
| policy_name | VARCHAR(255) | nullable | Denormalised display name |
| detection_method | VARCHAR(30) | NOT NULL | DETERMINISTIC / PATTERN_MATCH / NLP_CLASSIFIER / … |
| severity | VARCHAR(20) | NOT NULL | LOW / MEDIUM / HIGH / CRITICAL |
| confidence | FLOAT | NOT NULL | 0.0 – 1.0 |
| is_confirmed | BOOLEAN | NOT NULL | Confirmed by human reviewer |
| is_uncertain | BOOLEAN | NOT NULL | Detector was uncertain |
| explanation | TEXT | NOT NULL | Why this was flagged |
| recommended_action | TEXT | nullable | Suggested remediation |
| source_message_sequence | INTEGER | nullable | Which message in the transcript |
| source_speaker | VARCHAR(50) | nullable | "Agent" or "Customer" |
| evidence | JSONText | nullable | Supporting text snippets (PII-redacted) |
| created_at | DATETIME | NOT NULL | Violation creation time |

---

### `policies`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | GUID | PK | Internal UUID |
| policy_code | VARCHAR(50) | UNIQUE, NOT NULL | e.g. "POL-PRIV-001" |
| name | VARCHAR(255) | NOT NULL | Display name |
| description | TEXT | NOT NULL | Policy purpose |
| category | VARCHAR(50) | NOT NULL | PRIVACY_CONFIDENTIALITY / UNAUTHORIZED_COMMITMENTS / … |
| severity | VARCHAR(20) | NOT NULL | LOW / MEDIUM / HIGH / CRITICAL |
| is_active | BOOLEAN | NOT NULL, default True | Whether policy is enforced |
| detection_config | JSONText | NOT NULL | Rule patterns and config |
| current_version | INTEGER | NOT NULL, default 1 | Active version number |
| effective_date | DATETIME | NOT NULL | When policy came into force |
| created_at | DATETIME | NOT NULL | Record creation time |

---

### `policy_versions`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | GUID | PK | Internal UUID |
| policy_id | GUID | FK → policies.id, NOT NULL | Owning policy |
| version | INTEGER | NOT NULL | Version number |
| change_summary | TEXT | nullable | What changed in this version |
| detection_config | JSONText | NOT NULL | Config snapshot for this version |
| created_by | GUID | FK → users.id, nullable | User who made the change |
| created_at | DATETIME | NOT NULL | Version creation time |

---

### `alerts`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | GUID | PK | Internal UUID |
| call_id | GUID | FK → calls.id, nullable | Related call |
| audit_result_id | GUID | FK → audit_results.id, nullable | Related audit result |
| alert_type | VARCHAR(50) | NOT NULL | CRITICAL_VIOLATION / HIGH_RISK_CALL / REPEATED_VIOLATION / … |
| severity | VARCHAR(20) | NOT NULL | Inherited from triggering violation |
| status | VARCHAR(30) | NOT NULL | OPEN / ACKNOWLEDGED / INVESTIGATING / RESOLVED / CLOSED |
| title | VARCHAR(255) | NOT NULL | Short alert summary |
| description | TEXT | nullable | Full alert details |
| metadata_ | JSONText | nullable | Additional context |
| acknowledged_by | GUID | FK → users.id, nullable | User who acknowledged |
| acknowledged_at | DATETIME | nullable | Acknowledgement timestamp |
| resolved_at | DATETIME | nullable | Resolution timestamp |
| created_at | DATETIME | NOT NULL | Alert creation time |

---

### `analytics_snapshots`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | GUID | PK | Internal UUID |
| snapshot_date | DATE | NOT NULL | Date of the snapshot |
| metric_name | VARCHAR(100) | NOT NULL | e.g. "daily_calls", "avg_risk_score" |
| metric_value | FLOAT | NOT NULL | Numeric metric value |
| dimensions | JSONText | nullable | Breakdown dimensions (by agent, by category, etc.) |
| created_at | DATETIME | NOT NULL | Snapshot creation time |

---

## 5. Key Relationships

| Relationship | Cardinality | Notes |
|-------------|-------------|-------|
| calls → audit_jobs | 1:N | Reprocessing creates a new job |
| audit_jobs → audit_results | 1:1 (UNIQUE) | Exactly one result per completed job |
| audit_results → violations | 1:N | Zero or more per result |
| violations → policies | N:1 | Each violation references one policy |
| calls → alerts | 1:N | Zero or more alerts per call |
| users → policy_versions | 1:N | Tracks who made each policy change |
| users → auth_events | 1:N | Full auth event history |

---

## 6. Indexes

| Table | Column(s) | Type | Reason |
|-------|-----------|------|--------|
| calls | idempotency_key | UNIQUE | Deduplication lookups (Invariant I2) |
| calls | call_id | INDEX | Filter by external call ID |
| calls | agent_id | INDEX | Agent performance analytics |
| calls | status | INDEX | Status filter queries |
| audit_results | risk_band | INDEX | Risk-band filter and aggregation |
| audit_results | has_critical_violation | INDEX | Critical-call queries |
| violations | policy_id | INDEX | Policy violation counts |
| violations | severity | INDEX | Severity aggregation |
| alerts | status | INDEX | Open alert queries |
| policies | policy_code | UNIQUE | Lookup by code |
| policies | category | INDEX | Category filter |

---

## 7. Database Initialization

`backend/scripts/init_db.py` creates all tables via SQLAlchemy metadata:

```bash
python -I backend/scripts/init_db.py
```

This runs `Base.metadata.create_all(engine)` which produces `CREATE TABLE IF NOT EXISTS` for every model. Safe to run multiple times.

---

## 8. Seeding

`backend/scripts/seed_data.py` populates:

- **14 compliance policies** (POL-PRIV-001 through POL-GENERAL-004) covering all 6 categories
- **3 users:**
  - `admin@voiceguard.demo` / `Admin@12345` (ADMIN)
  - `analyst@voiceguard.demo` / `Analyst@12345` (COMPLIANCE_ANALYST)
  - `viewer@voiceguard.demo` / `Viewer@12345` (VIEWER)
- **10 sample calls** with varied transcripts (safe, violation, adversarial cases)

```bash
python -I backend/scripts/seed_data.py
```

Seeding is idempotent: existing records are skipped.

---

## 9. Migration Strategy (Production)

Alembic is included for production schema migrations:

```bash
# Generate a migration
alembic revision --autogenerate -m "add_new_column"

# Apply migrations
alembic upgrade head

# Rollback one step
alembic downgrade -1
```

The `alembic/env.py` imports `Base.metadata` from `app.database.base` so all models are discovered automatically.

> **SQLite note:** SQLite has limited `ALTER TABLE` support. For production use PostgreSQL. Alembic migrations that add non-nullable columns must include a `server_default`.

---

## 10. Query Patterns

### Eager loading (required for async)

SQLAlchemy's async mode does not support lazy loading. Always use `selectinload` for related objects:

```python
from sqlalchemy.orm import selectinload

result = await db.execute(
    select(AuditJob)
    .where(AuditJob.id == job_id)
    .options(selectinload(AuditJob.result))
)
job = result.scalar_one_or_none()
# job.result is now safely accessible
```

### Pagination

```python
offset = (page - 1) * page_size
result = await db.execute(
    select(Call)
    .order_by(Call.created_at.desc())
    .limit(page_size)
    .offset(offset)
)
calls = result.scalars().all()
```

### Aggregation

```python
total = await db.scalar(select(func.count(Call.id)))
avg_score = await db.scalar(
    select(func.avg(AuditResult.risk_score))
    .where(AuditResult.risk_band == RiskBand.CRITICAL)
)
```

---

## 11. Performance Considerations

| Concern | Mitigation |
|---------|-----------|
| N+1 queries on violations | Use `selectinload(AuditResult.violations)` |
| Large transcript storage | `payload_size_bytes` tracked; consider S3 for transcripts > 1 MB in prod |
| Analytics aggregations | Pre-computed `analytics_snapshots` table for dashboard KPIs |
| Connection pool exhaustion | `POOL_SIZE=5`, `MAX_OVERFLOW=10`; tune per deployment |
| Index coverage | risk_band, severity, status columns indexed for common filter queries |
| JSON queries on SQLite | JSONText stored as TEXT on SQLite; for production JSON queries use PostgreSQL's JSONB operators |
