# VoiceGuard AI — Performance Benchmarks

## Summary

| Metric | Value | Notes |
|--------|-------|-------|
| Target throughput | 100K calls/day | 1.16 calls/second average |
| Audit latency (deterministic) | < 50ms | 14 policies, regex only |
| Audit latency (with LLM) | 500–2000ms | Depends on LLM API latency |
| API p95 latency (ingest) | ~80ms | Deterministic path |
| DB connection pool | 15 connections | pool_size=5, max_overflow=10 |
| Max parallel audits (1 worker) | 4 | CELERY_WORKER_CONCURRENCY=4 |
| Risk engine complexity | O(n) | n = active policies |

---

## 1. Throughput Analysis

### Target Workload

```
100,000 calls/day
  ÷ 86,400 seconds/day
= 1.157 calls/second (average)
```

### Peak Load (8-hour business day)

If 80% of calls arrive during an 8-hour window:

```
80,000 calls ÷ 28,800 seconds = 2.78 calls/second (peak)
```

### Burst Capacity

A single async FastAPI worker can handle well above this:

- Each audit is primarily I/O-bound (DB reads/writes, optional LLM)
- Python async I/O can multiplex hundreds of concurrent requests
- With `CELERY_WORKER_CONCURRENCY=4` and 1 worker: 4 audits in flight simultaneously
- DB connection pool of 15 handles 15 concurrent DB operations

**Conclusion:** 100K calls/day requires no horizontal scaling with the default configuration.

---

## 2. Audit Latency Breakdown

### Deterministic Path (no LLM)

| Step | Estimated Time |
|------|---------------|
| Auth token verification (JWT decode) | 0.1–0.5ms |
| DB read: check idempotency key | 1–3ms |
| DB write: create Call + AuditJob | 2–5ms |
| PII redaction (regex over transcript) | 0.5–2ms |
| Policy engine: 14 rules × regex match | 1–5ms |
| Risk engine: score calculation | < 0.1ms |
| DB write: AuditResult + Violations | 2–5ms |
| Alert check + create if needed | 1–3ms |
| **Total (p50)** | **~15ms** |
| **Total (p95, with DB variance)** | **< 50ms** |

### With LLM Semantic Layer

| Step | Estimated Time |
|------|---------------|
| All deterministic steps | ~15ms |
| LLM API call (gpt-4o-mini) | 300–1500ms |
| **Total (p50)** | **~400ms** |
| **Total (p95)** | **~2000ms** |

The LLM layer is optional and controlled by `LLM_PROVIDER=openai`. When disabled (default), the system is entirely sub-100ms.

---

## 3. Risk Engine Complexity

### Algorithm

```
R = min(100, Σ wᵢ × cᵢ × mᵢ)

where:
  wᵢ = severity weight (LOW=20, MEDIUM=40, HIGH=70, CRITICAL=100)
  cᵢ = confidence score [0.0, 1.0]
  mᵢ = detection method multiplier (DETERMINISTIC=1.0, NLP=0.9, LLM=0.85)
```

### Time Complexity

- O(n × t) where:
  - n = number of active policies
  - t = average transcript length in tokens
- With 14 policies and a 500-word transcript: negligible
- Each regex is pre-compiled at module load time
- Final score calculation: O(k) where k = matched violations (usually 0–3)

### Worked Example

| Policy | Severity | Confidence | Method | Weight | Contribution |
|--------|----------|------------|--------|--------|--------------|
| POL-PRIV-001 | CRITICAL | 1.0 | DETERMINISTIC | 100 | 100 × 1.0 × 1.0 = 100 |

Final score = min(100, 100) = **100** — CRITICAL band, alert generated.

| Policy | Severity | Confidence | Method | Weight | Contribution |
|--------|----------|------------|--------|--------|--------------|
| POL-COMMIT-001 | HIGH | 0.9 | DETERMINISTIC | 70 | 70 × 0.9 × 1.0 = 63.0 |
| POL-MISLEAD-001 | MEDIUM | 0.8 | NLP | 40 | 40 × 0.8 × 0.9 = 28.8 |

Final score = min(100, 63.0 + 28.8) = **91.8** — CRITICAL band (CRITICAL override at 90).

---

## 4. Database Performance

### SQLite (Local Dev)

| Operation | Typical Latency |
|-----------|----------------|
| Single row read | 0.1–1ms |
| Single row write | 1–5ms |
| Multi-row query (100 rows) | 1–10ms |
| Analytics aggregation | 5–50ms |

SQLite serialises writes — concurrent ingest will queue. Acceptable for development and demo, not for production.

### PostgreSQL (Production)

| Operation | Typical Latency |
|-----------|----------------|
| Single row read (index scan) | 0.5–2ms |
| Single row write | 1–5ms |
| Multi-row query (100 rows) | 2–10ms |
| Analytics aggregation | 10–100ms |

PostgreSQL supports true concurrent writes and benefits from the async connection pool.

### Connection Pool Configuration

```
DATABASE_POOL_SIZE=5        # Always-open connections
DATABASE_MAX_OVERFLOW=10    # Burst connections
# Total max = 15 concurrent DB operations
```

Under 100K/day (1.16 req/s), 5 base connections is more than sufficient. At 10× load (11.6 req/s), the overflow pool handles the burst.

---

## 5. Celery Scaling Formula

```
Parallel audit capacity = N_workers × CELERY_WORKER_CONCURRENCY

Throughput (calls/hour) = Parallel_capacity × (3600 / latency_seconds)
```

### Example: Deterministic audits (p50 = 0.015s)

| Workers | Concurrency | Parallel | Calls/hour |
|---------|-------------|----------|------------|
| 1 | 4 | 4 | 960,000 |
| 2 | 4 | 8 | 1,920,000 |
| 4 | 4 | 16 | 3,840,000 |

Even with 1 worker at concurrency 4, the system can process far beyond 100K calls/day.

### Example: LLM-enabled audits (p50 = 0.4s)

| Workers | Concurrency | Parallel | Calls/hour |
|---------|-------------|----------|------------|
| 1 | 4 | 4 | 36,000 |
| 2 | 4 | 8 | 72,000 |
| 4 | 4 | 16 | 144,000 |

For LLM-enabled mode, 2 workers handles 100K/day comfortably (100K ÷ 24 ≈ 4,167/hour).

---

## 6. API Latency Budget

For a typical `POST /api/v1/calls` request (ingest + audit, deterministic):

```
Total budget: ~50ms (p95 target)

  Auth middleware (JWT decode):        0.5ms
  Rate limit check:                    0.1ms
  DB: idempotency lookup:              2ms
  DB: create Call record:              3ms
  DB: create AuditJob:                 2ms
  PII redaction:                       1ms
  Policy engine (14 rules):            3ms
  Risk scoring:                        0.1ms
  DB: write AuditResult:               3ms
  DB: write Violations (0–N):          2ms
  DB: update Call status:              2ms
  Alert check + create:                1ms
  Response serialization:              0.5ms
  Network (loopback):                  ~0ms
  ─────────────────────────────────────────
  Total (p50):                         ~20ms
  Total (p95, with DB jitter):         ~50ms
```

---

## 7. Memory Profile

### Baseline (backend only, no load)

| Component | Memory |
|-----------|--------|
| Python interpreter + FastAPI | ~60MB |
| SQLAlchemy pool (5 connections) | ~5MB |
| Pydantic models + app code | ~15MB |
| **Baseline** | **~80MB** |

### Per-Audit Peak

| Component | Memory |
|-----------|--------|
| Transcript (5KB average) | ~20KB |
| Policy engine result objects | ~10KB |
| Risk score + contributions | ~5KB |
| SQLAlchemy ORM objects | ~20KB |
| **Per-audit peak** | **~55KB** |

At 4 concurrent audits: +220KB above baseline — negligible.

### Total Production Recommendation

- **Minimum:** 512MB RAM
- **Recommended:** 2GB RAM (leaves headroom for PostgreSQL client, logging, Celery worker on same host)

---

## 8. Stress Test Scenarios

### 10× Load (11.6 calls/second)

- **Deterministic path:** Handled comfortably by async worker + DB pool
- **Connection pool:** 10 overflow connections, ~11.6 × 0.02s = 0.23 connections in use on average — well within limits
- **Bottleneck:** None with default config

### 100× Load (116 calls/second)

- **DB pool:** Becomes the bottleneck at ~15 concurrent connections
- **Mitigation:** Increase `DATABASE_POOL_SIZE=50`, `DATABASE_MAX_OVERFLOW=100`, or use PgBouncer as a connection pooler
- **Celery:** With 4 workers at concurrency 4, 16 parallel audits; at 0.015s each, throughput is 1,067/second — no bottleneck
- **Bottleneck:** PostgreSQL connection pool, not the application

### LLM-Enabled at 100K/day

- LLM adds 400ms average latency per audit
- 100K/day ÷ 86,400s = 1.16/s; with 4 concurrent LLM calls in flight, steady state is fine
- **Risk:** LLM API rate limits (OpenAI gpt-4o-mini: 500 RPM on tier 1). At 1.16/s = ~70 RPM — well within limits
- **Mitigation for higher load:** Add LLM result caching for identical transcript snippets

---

## 9. Bottlenecks and Mitigations

| Bottleneck | Trigger | Mitigation |
|------------|---------|------------|
| DB write contention (SQLite) | >2 concurrent writes | Switch to PostgreSQL (use `DATABASE_URL=postgresql+asyncpg://...`) |
| PostgreSQL connection pool | >15 concurrent requests | Increase `DATABASE_MAX_OVERFLOW`, or add PgBouncer |
| LLM API rate limit | >500 LLM calls/minute | Cache identical inputs, use a faster tier, or add LLM call queuing |
| Celery queue backlog | Audit workers slower than ingest | Add more Celery workers |
| Memory (large transcripts) | Transcripts >100KB | Enforce `MAX_PAYLOAD_SIZE` check at ingestion |
| CPU (regex on very long transcripts) | Transcripts >50K tokens | Pre-process: truncate or chunk at ingestion |

---

## 10. Monitoring Recommendations

Track these metrics in production:

| Metric | Alert Threshold | Significance |
|--------|----------------|--------------|
| `audit_latency_p95` | > 500ms | Policy engine or DB slowdown |
| `failed_audits_rate` | > 1% | Audit service errors |
| `critical_violations_rate` | > 5% | Unusual spike in violations |
| `db_pool_overflow` | > 50% of time | Need to increase pool or scale DB |
| `celery_queue_depth` | > 100 pending | Workers not keeping up with ingest |
| `llm_error_rate` | > 5% | LLM API issues |
| `api_error_5xx` | > 0.1% | Backend health |
| `token_refresh_rate` | spike | Session hijack or token theft attempt |

Recommended stack: Prometheus (scrape FastAPI `/metrics`), Grafana for dashboards, PagerDuty for alerts.
