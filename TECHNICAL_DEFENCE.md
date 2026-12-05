# VoiceGuard AI — Technical Defence Preparation

This document prepares for a deep technical evaluation by the Yubi engineering team. Each section answers expected questions with the reasoning behind design decisions.

---

## 1. Architecture Overview

### Technology Choices

**FastAPI over Django/Flask**

FastAPI was chosen deliberately. Django is a batteries-included framework oriented around synchronous ORM and template rendering — excellent for traditional CRUD apps, but its async support is bolted on and SQLAlchemy async requires jumping through several hoops. Flask is synchronous by nature. FastAPI is async-first: every endpoint is a coroutine, Pydantic models handle validation automatically, and the OpenAPI schema generation is built in. For a system that needs to handle burst ingest of voice call transcripts while running I/O-bound audit pipelines, async throughout is the right primitive.

**SQLAlchemy Async over other ORMs**

SQLAlchemy 2.0's async extension gives us the full power of a production ORM — relationship loading, migrations via Alembic, cross-database portability — with true async I/O. The alternative (Tortoise ORM, SQLModel) either has a smaller ecosystem or is built on top of SQLAlchemy anyway. The key constraint was async: synchronous ORM in an async FastAPI app creates a "blocking the event loop" problem that kills throughput.

**React + TypeScript + Vite over Next.js or plain HTML**

The compliance dashboard is a genuinely complex interactive UI: real-time call status, analytics charts, policy management. A server-rendered framework like Next.js adds complexity without benefit (there is no SEO requirement, no server-side data at render time beyond what the API provides). React SPA + Vite is the simplest setup that handles the complexity. TypeScript catches integration errors (API response shape mismatches) at compile time rather than at demo time.

**SQLite for local dev, PostgreSQL for production**

SQLite requires zero infrastructure. A developer can clone the repo, run `start_local.bat`, and have a working system in under 2 minutes. The cross-database type system (`GUID`, `JSONText` TypeDecorators) means no code changes are needed when switching to PostgreSQL — only the `DATABASE_URL` environment variable.

---

## 2. Design Principles Applied

**Single Responsibility:** Each Python module has one job. `policy/engine.py` matches rules. `analyzers/risk_engine.py` computes scores. `services/audit_service.py` orchestrates the pipeline. `api/v1/endpoints/calls.py` handles HTTP concerns only.

**Open/Closed:** New policy rules can be added to `DETERMINISTIC_RULES` without modifying the engine. New detection methods (NLP, LLM) integrate via the `DetectionResult` dataclass without touching the risk engine.

**Dependency Inversion:** Database sessions are injected via FastAPI's `Depends(get_db)`. Auth is injected via `Depends(require_analyst_or_admin)`. The business logic never creates its own dependencies.

**Repository Pattern (light):** Database queries are encapsulated in service modules (`analytics/service.py`, `services/audit_service.py`) rather than scattered across endpoints.

**Idempotency:** Every mutating operation (ingest, audit) is idempotent. Submitting the same call twice returns the existing result. This is essential for reliable at-least-once delivery semantics (Invariant I2).

---

## 3. Technical Questions — Deep Answers

### Q1: Why async throughout?

The audit pipeline is almost entirely I/O-bound: read the call transcript from the database, optionally call an external LLM API, write the audit result back to the database. I/O-bound work is exactly what async is designed for.

With synchronous code, each request ties up a thread while waiting for I/O. Python's GIL means threads don't truly parallelise CPU work anyway. Under burst load — say, 50 calls arriving in a second — a sync server needs 50 threads, each consuming ~1MB of stack space. An async server handles all 50 on a single event loop, interleaving them during their I/O waits.

The practical impact: a single async uvicorn worker can handle hundreds of concurrent in-flight requests that are waiting on I/O. For 100K calls/day (1.16/second average), async makes the difference between needing 1 server and needing 10.

SQLAlchemy's async extension (`create_async_engine`, `AsyncSession`) uses `aiosqlite` for SQLite and `asyncpg` for PostgreSQL — both are native async drivers that don't block the event loop during query execution.

### Q2: Why deterministic regex first, not ML?

Three reasons: auditability, testability, and speed.

Auditability: when a compliance analyst asks "why was this call flagged CRITICAL?", the answer must be defensible in a regulatory context. "The regex `\bpassword\s*(?:is|:)\s*\S+` matched the text 'your password is abc123'" is a complete, unambiguous explanation. "The neural network assigned a 0.94 probability to 'credential disclosure'" is not.

Testability: Invariant I8 requires that identical inputs always produce identical outputs. Regex matches are purely deterministic. ML models can drift with retraining, produce different outputs on different hardware, and are harder to unit test with synthetic data.

Speed: 14 compiled regex rules run against a 500-word transcript in under 2ms. Even the most lightweight NLP model adds 50–200ms and requires GPU resources for production scale. For a system targeting sub-50ms audit latency, regex first is the only viable choice.

ML is an optional enhancement layer (`DetectionMethod.NLP_CLASSIFIER`, `LLM_SEMANTIC`) that runs after deterministic rules — it can catch subtler violations that regex misses, but it doesn't replace the deterministic layer.

### Q3: Why R = min(100, Σwᵢ×cᵢ×mᵢ)?

The formula was designed for three properties: transparency, composability, and bounded output.

**Transparency:** Every term in the sum maps directly to a detected violation. The final score comes with a full `score_breakdown` showing each policy's contribution, its weight, confidence, and multiplier. An auditor can verify the arithmetic by hand.

**Composability:** A call with two HIGH violations scores higher than one with a single HIGH violation. The additive structure reflects real risk — compounding violations are genuinely more dangerous. A CRITICAL violation alone produces a score of `100 × 1.0 × 1.0 = 100`, which saturates the max.

**Bounded output:** `min(100)` prevents pathological cases where many small violations produce absurdly high scores. The scale 0–100 is intuitive and maps cleanly to risk bands (SAFE: 0–19, LOW: 20–39, MEDIUM: 40–69, HIGH: 70–89, CRITICAL: 90–100).

The CRITICAL override (`has_critical_violation → score ≥ 90`) ensures that no amount of LLM uncertainty or low confidence can soften a confirmed CRITICAL violation below the alert threshold.

### Q4: Why SHA-256 for idempotency keys?

The idempotency key is `SHA-256(call_id)[:64]`. SHA-256 gives us:

- **Determinism:** Same input always produces same key
- **Collision resistance:** No two distinct call IDs produce the same key (practically speaking)
- **Fixed length:** 64-character hex string regardless of input length, fits in a VARCHAR(64) column with a unique index

The alternative — using `call_id` directly as the unique key — would work too, but call IDs from voice platforms can be arbitrary strings of varying length and character set. Hashing normalises them. The `:64` truncation is safe because SHA-256 has 2^256 possible outputs; truncating to 64 hex chars (32 bytes) leaves 2^128 entropy — astronomically collision-resistant.

Invariants I2 and I12 require that duplicate submissions don't create duplicate audits. The idempotency key enforces this at the database level (unique constraint) rather than at the application level, which prevents race conditions.

### Q5: Why GUID TypeDecorator instead of native UUID columns?

SQLite has no UUID type. If we used `Column(UUID(as_uuid=True))`, the code would fail on SQLite and require conditional logic everywhere. The `GUID` TypeDecorator stores UUIDs as `CHAR(36)` on SQLite and as native `UUID` on PostgreSQL, transparently:

```python
class GUID(TypeDecorator):
    impl = String(36)
    def process_bind_param(self, value, dialect):
        if value is None: return None
        return str(value)  # UUID → string for SQLite
    def process_result_value(self, value, dialect):
        if value is None: return None
        return UUID(value)  # string → UUID object on read
```

This approach means: zero conditional code in the application, full UUID semantics everywhere, and a single `DATABASE_URL` change to switch between SQLite and PostgreSQL. The same pattern applies to `JSONText` (JSON vs. TEXT column type).

### Q6: Why not store raw PII?

PII redaction runs before the transcript is persisted to the database. This is a deliberate data-minimisation choice driven by several considerations:

**Regulatory risk:** Storing full call transcripts with names, account numbers, and credentials creates liability under GDPR (Article 5: data minimisation), PCI-DSS (card data retention rules), and financial services regulations. Redacting at ingestion means the system is out of scope for most of these.

**Violation detection still works:** Policy violations are detected on the redacted transcript. The regex rules look for structural patterns ("your password is X", "account number is XXXX") — the specific values don't matter for detection, only the pattern.

**Auditability:** The violation record stores the matched pattern and the surrounding context, not the raw sensitive value. A compliance analyst knows *what kind* of violation occurred without needing to see the actual password.

Invariant I9 specifically codifies this: "PII redaction runs before any audit result is persisted."

### Q7: Why bcrypt 4.0.1 specifically?

This is a dependency compatibility issue. `passlib` 1.7.4 is the leading Python password hashing library — it provides a clean API (`verify_password`, `hash_password`) over multiple underlying hash implementations. It internally imports from `bcrypt` to access the bcrypt algorithm.

In `bcrypt` 5.x, the internal API that `passlib` calls was refactored. `passlib` 1.7.4 hasn't been updated to track this change (the library has been in maintenance mode). Importing `passlib.hash.bcrypt` with bcrypt 5.x raises an `AttributeError` at startup, breaking authentication entirely.

The fix is to pin `bcrypt==4.0.1`, which maintains the API surface that passlib expects. This is documented in `requirements-local.txt` and `requirements.txt`. The alternative — replace passlib with `bcrypt` directly — was considered but rejected because it would require more refactoring for a marginal gain.

### Q8: Why selectinload for AuditJob.result?

SQLAlchemy's async session doesn't support lazy loading. In synchronous SQLAlchemy, accessing `job.result` after `db.close()` triggers a lazy SELECT automatically. In async SQLAlchemy, this raises `sqlalchemy.exc.MissingGreenlet: greenlet_spawn has not been called` because there's no synchronous context to run the implicit query.

The solution is eager loading: tell SQLAlchemy to load the relationship in the same async context as the parent query:

```python
result = await db.execute(
    select(AuditJob)
    .options(selectinload(AuditJob.result))
    .where(AuditJob.call_id == call.id)
)
```

`selectinload` issues a second `SELECT ... WHERE id IN (...)` query immediately after the parent query, loading all related objects before the session context can close. `joinedload` (a JOIN in the same query) is an alternative, but `selectinload` is preferred for one-to-many relationships to avoid Cartesian product row multiplication.

### Q9: How does the audit pipeline work end-to-end?

The pipeline is an eight-step sequential process, each step producing durable state:

1. **Ingest:** `POST /api/v1/calls` receives a JSON payload with `call_id`, `agent_id`, `transcript`, and metadata.

2. **Idempotency check:** `SHA-256(call_id)` is looked up in the `calls.idempotency_key` unique index. If found, the existing Call is returned immediately (HTTP 202, same response).

3. **Call record:** A `Call` row is created with `status=QUEUED`. The transcript is PII-redacted at this point.

4. **AuditJob:** An `AuditJob` row is created with `status=PENDING`, linked to the Call.

5. **Dispatch:** If `settings.use_celery` is True, the job ID is published to the `audits` Celery queue. Otherwise, `run_audit(db, job)` is called synchronously in the same request context.

6. **Audit execution (`run_audit`):** Load the Call, run the policy engine (deterministic rules, optionally NLP/LLM), compute the risk score, create `AuditResult` and `Violation` rows. Update `Call.status = COMPLETED`.

7. **Alert creation:** If `risk_score ≥ 90` or any CRITICAL violation is present, an `Alert` row is created with `type=CRITICAL_VIOLATION`.

8. **Response:** The original `POST /calls` endpoint returns immediately with `status=202 Accepted` and the Call object. Status can be polled via `GET /api/v1/calls/{id}/status`.

### Q10: What happens if audit fails?

If `run_audit` raises an unhandled exception:

- The `AuditJob.status` is set to `FAILED`
- `AuditJob.error_message` stores the exception message
- `Call.status` is set to `FAILED`
- The exception is logged with `structlog` including the job ID and call ID
- No `AuditResult` or `Violation` rows are created
- The request does not 500 — the failure is contained within the audit service

A failed audit can be retried via `POST /api/v1/audits/{audit_job_id}/reprocess`. The endpoint creates a new `AuditJob` for the same call and re-runs the pipeline. The old failed job is preserved for audit trail purposes.

If the Celery worker crashes mid-audit (the process is killed), Celery's task acknowledgement model means the message remains in the queue and will be retried by another worker.

### Q11: How is policy versioning handled?

Every Policy has a current version and a history of `PolicyVersion` records. When a policy is updated, the old `detection_config` is archived in `PolicyVersion` with a timestamp and change summary.

Each `AuditResult` stores two version fields:
- `audit_version`: the version of the audit pipeline itself
- `detector_version`: the version of the policy detection configuration used

This satisfies Invariant I11 (audit reproducibility): given an `AuditResult`, you can reconstruct exactly what rules were active at the time of the audit and re-run the pipeline to verify the result. Historical audits are never invalidated by policy changes.

### Q12: Why not use a dedicated message queue for 100K/day?

At 1.16 calls/second average, the system is not queue-bound. The synchronous audit path (`use_celery=False`) processes each audit in-process before returning the response — this works fine for local development and even moderate production loads.

Celery is provided as an optional scaling mechanism, not a requirement. The design philosophy is: start simple, add complexity only when needed. A message queue adds operational overhead (Redis deployment, worker management, dead-letter queues, monitoring). For a system where the target throughput is 1.16/second and audit latency is 20ms, that overhead is not justified by default.

If the system grew to 1M calls/day (11.6/second), or if the LLM layer were enabled (pushing latency to 500ms), Celery would become necessary to avoid blocking the HTTP response on audit completion.

### Q13: What is the confidence multiplier (mᵢ)?

The multiplier encodes our certainty about the detection method:

| Method | Multiplier | Rationale |
|--------|------------|-----------|
| `DETERMINISTIC` | 1.0 | Regex match is binary and certain |
| `PATTERN_MATCH` | 1.0 | Exact string matching |
| `NLP_CLASSIFIER` | 0.9 | Trained classifier can have false positives |
| `CONTEXTUAL_ANALYSIS` | 0.9 | Context-sensitive but not guaranteed |
| `LLM_SEMANTIC` | 0.85 | LLMs can hallucinate or misunderstand |

The multiplier scales down the contribution of uncertain detections to the risk score. A CRITICAL violation detected by an LLM contributes `100 × c × 0.85` rather than `100 × c × 1.0`. This prevents a hallucinating LLM from driving false CRITICAL alerts.

Violations detected by uncertain methods are also flagged `is_uncertain=True`, allowing compliance analysts to prioritise review of certain detections over uncertain ones.

### Q14: How are the 14 invariants verified?

Each invariant has at least one automated test in `backend/tests/test_invariants.py`. The test suite is run with `pytest` and all 74 tests must pass for a build to be considered valid.

The invariants cover:
- **I1–I3:** Audit completeness, idempotency, ordering
- **I4–I6:** Risk score bounds, band mapping, CRITICAL override
- **I7–I9:** PII redaction, policy rule integrity, determinism
- **I10–I11:** Call status lifecycle, audit versioning
- **I12–I14:** Duplicate prevention, alert generation, data retention

Invariants are not just documentation — they are executable assertions. Any refactor that breaks an invariant fails the test suite immediately.

---

## 4. Edge Cases

### Two requests for the same call_id arrive simultaneously

The idempotency key has a unique database constraint. The first request to reach the `INSERT` wins; the second gets a unique constraint violation, which the application catches and translates into "return the existing call." In SQLite, writes are serialised so this is handled gracefully. In PostgreSQL, concurrent `INSERT` with the same unique key causes one to fail at the DB level — the application handles `IntegrityError` and falls back to a `SELECT`.

The result: exactly one Call record, exactly one AuditJob. Neither request errors out from the client's perspective — both receive HTTP 202 with the same Call response.

### Audit service crashes mid-audit

If `run_audit` is interrupted mid-execution (process killed, exception), the AuditJob status remains `PENDING` or `RUNNING` depending on when the crash occurred. The `process_pending.py` script can be run to pick up and re-execute PENDING jobs. For Celery, the task is unacknowledged and will be requeued automatically.

The database is never left in a partially-written state because SQLAlchemy wraps each audit in a transaction. If `db.commit()` hasn't been called, the incomplete writes are rolled back automatically when the session closes.

### LLM API is down

The LLM layer is optional and isolated. If the OpenAI API returns an error (timeout, 500, rate limit), the audit service falls back gracefully: the LLM violations are skipped, and the audit completes with only deterministic results. The `AuditResult.is_uncertain` flag is set to `True` to indicate the audit may be incomplete.

This is the right failure mode: a partial audit with known uncertainty is better than a failed audit. The compliance team can filter on `is_uncertain=True` and manually review those calls.

### Policy rules produce conflicting severity for the same text

This can't happen in the current implementation because each policy rule produces an independent `DetectionResult`. If text matches both a HIGH and a CRITICAL rule, both violations are recorded independently and both contribute to the risk score. The score formula is additive — there is no "conflict resolution" needed. The CRITICAL violation forces `score ≥ 90` regardless.

If two rules have identical `policy_code` (a configuration error), the second match overwrites the first in the violations list — but the unique constraint on `(audit_result_id, policy_id)` in the database prevents duplicate violation records.

---

## 5. Scaling to 10M Calls/Day

10M/day = 115 calls/second average, ~350 calls/second at peak (3× average during business hours).

### What changes:

**Database:** PostgreSQL with read replicas. Analytics queries go to replicas; writes to primary. PgBouncer as a connection pooler in front of PostgreSQL to handle thousands of application connections mapped to a smaller PostgreSQL connection count.

**Application tier:** 10–20 uvicorn instances behind a load balancer (nginx or AWS ALB). Stateless design means horizontal scaling is trivial — no sticky sessions, no shared in-process state.

**Celery workers:** 20–40 workers at concurrency 8 = 160–320 parallel audits. At 115 calls/second × 0.015s audit time = 1.7 concurrent audits needed on average. Even with 10× burst, 20 workers is overkill — but cheap insurance.

**Queue:** Redis cluster (3-node) for Celery. At 115 messages/second, single Redis handles up to 100K operations/second — no clustering needed until 10× more.

**LLM at scale:** Requires a caching layer (Redis cache keyed on transcript hash) and potentially a self-hosted model (Llama, Mistral) to avoid per-call API costs. At 10M calls/day × $0.0001/call LLM cost = $1,000/day.

**Analytics:** Pre-aggregate daily metrics into a time-series table (or use ClickHouse) to avoid running expensive aggregations over 10M+ rows on every dashboard load.

---

## 6. Testing Strategy

**Why unit tests over integration tests?**

The 74 unit tests run in 0.48 seconds without any external services. This is intentional: fast tests get run. Integration tests that need a live database or running server tend to be run rarely and catch problems late.

The critical business logic — invariants, policy rules, risk scoring — is tested in isolation with synthetic inputs. This catches regressions immediately and makes the tests readable as documentation of expected behavior.

**What's not covered by unit tests:**

- End-to-end API flows (would need a test database)
- Frontend behavior (would need Playwright/Cypress)
- Celery task execution (would need a live Redis)

These are acceptance tests that would be valuable for a production system but were prioritised below unit test coverage for a 48-hour challenge.

**The invariant tests are especially valuable** because they encode the system's correctness contracts. Any refactor that changes observable behavior will break an invariant test, alerting the developer immediately.

---

## 7. What Would I Improve With More Time?

**Alembic migration baseline:** Currently `init_db.py` calls `Base.metadata.create_all()`. For production, Alembic should manage all schema changes with a proper migration history.

**Integration test suite:** A pytest fixture that starts a PostgreSQL database (testcontainers) and runs full API flows against it. This would catch ORM-level bugs that unit tests can't.

**LLM caching:** Cache LLM analysis results keyed on a hash of the transcript segment. Identical violation patterns (the same scripted phrase appearing in many calls) would be analysed once and cached.

**Webhook delivery:** Instead of polling `GET /calls/{id}/status`, the system could POST to a client-registered webhook URL when an audit completes. Push is better than poll for high-volume clients.

**Policy simulation:** A dry-run endpoint that runs a transcript through the policy engine without persisting anything — useful for policy authors testing new rules before activating them.

**Frontend testing:** Unit tests for React components (Vitest + Testing Library) and E2E tests (Playwright) for critical flows (login, ingest, view results).

---

## 8. Comparison to Production Compliance Systems

Production compliance monitoring systems (Verint, NICE, Cognigy) share several characteristics with VoiceGuard:

**What VoiceGuard does well:**
- Policy-driven, explainable violation detection (some commercial systems are black-box ML)
- Deterministic reproducibility of audit results (Invariant I8)
- Clean API-first design suitable for integration with any voice platform
- Risk scoring with full breakdown (most commercial tools only provide pass/fail)

**Where production systems go further:**
- **Audio analysis:** Production systems work on the raw audio waveform (tone detection, silence analysis, over-talking detection). VoiceGuard works on transcripts — it needs a speech-to-text upstream (Whisper, Google STT).
- **Speaker diarisation:** Identifying which words are agent vs. customer. VoiceGuard accepts pre-diarised transcripts but doesn't perform diarisation itself.
- **Real-time streaming:** Production systems analyse calls as they happen (100ms latency). VoiceGuard is a post-call batch processor.
- **Regulatory reporting:** Automated generation of regulatory reports (MiFID II, FINRA). VoiceGuard's analytics are a foundation but not a complete regulatory reporting tool.
- **Model fine-tuning:** Production systems continuously fine-tune their detection models on labelled feedback. VoiceGuard has the feedback mechanism (`FeedbackLabel`) but no automated training loop.

VoiceGuard is better characterised as a production-grade prototype: it has the right architecture, the right data model, and the right API surface to grow into a full compliance system. The core audit pipeline is solid; the gaps are in adjacent capabilities (audio processing, real-time streaming, regulatory reporting) rather than in the audit logic itself.
