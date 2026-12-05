# VoiceGuard AI — Voice Agent Safety & Compliance Platform

**Challenge:** Yubi Engineering Campus Challenge — Problem 4
**Candidate:** Bodanampati Mohith | bodanampatimohith01@gmail.com
**Institution:** [YOUR INSTITUTION]
**Roll Number:** [YOUR ROLL NUMBER]
**GitHub:** https://github.com/BodanampatiMohith/VoiceGuard-AI.git
**Submission Date:** December 2026

---

## 1. Problem Statement

Financial institutions are increasingly deploying autonomous AI voice agents to handle customer calls at scale — loan inquiries, account support, collections, onboarding. These agents are fast, available 24/7, and far cheaper than human agents. But they come with a serious oversight problem: once an AI is handling thousands of calls a day, nobody is actually listening to what it says.

That gap creates real risk. A voice agent might read out an account number or PIN to the wrong person. It might promise a refund, approve a credit line, or commit to a waiver that no human ever authorized. It might give a customer incorrect information about their loan terms, exposing the company to regulatory action. In each of these cases, the harm is done the moment the words leave the agent's "mouth" — and the company only finds out later, if at all.

The compliance challenge is a volume problem. At 100,000 calls per day, a team of analysts cannot manually review more than a small fraction of recordings. Random sampling misses systematic problems. Keyword alerts produce too many false positives to act on. And when regulators ask for evidence that the institution has controls in place, "we checked a sample" is not a satisfying answer.

What's missing is a system that treats every call as an audit event — one that checks each transcript against a versioned set of policies the moment the call ends, produces a risk score with a clear explanation of how it was calculated, surfaces only the calls that genuinely need human attention, and generates a paper trail that holds up under scrutiny. That system also needs to handle edge cases correctly: duplicate submissions shouldn't trigger double-audits, sensitive customer data shouldn't be stored in violation records, and a score calculated today should produce the same result if someone recalculates it six months from now. VoiceGuard AI is built to solve exactly this.

---

## 2. Solution Architecture

VoiceGuard AI is a five-layer platform:

| Layer | Technology | Responsibility |
|---|---|---|
| REST API | FastAPI, JWT, RBAC | Ingest, query, analytics, alerts |
| Policy Engine | Python regex + NLP | Deterministic violation detection |
| Risk Engine | Weighted formula | Transparent, configurable scoring |
| PII Redaction | Regex patterns | Strip credentials before storage |
| Analytics + Alerting | SQLAlchemy aggregates, React | Dashboard + compliance alerts |

**Stack:** Python 3.12 / FastAPI 0.104 / SQLAlchemy 2 async (SQLite dev, PostgreSQL prod) / React 18 / TypeScript / Vite 4 / Celery + Redis (async workers).

---

## 3. Core Innovation

**Deterministic Policy Engine (Invariant I8):** Every rule is a versioned regex pattern. Identical inputs always produce identical outputs — no non-deterministic LLM calls in the critical detection path. This satisfies regulatory auditability requirements.

**Transparent Risk Formula:** `R = min(100, Σ wᵢ × cᵢ × mᵢ)` where `wᵢ` is the severity weight, `cᵢ` is detection confidence, and `mᵢ` is a context multiplier. Every score ships with a per-violation breakdown. A CRITICAL violation forces `score ≥ 90` regardless of other factors (Invariant I4). No black boxes.

**14 Automated System Invariants:** Mathematical guarantees verified by unit tests on every CI run. These cover score bounds (I3), band consistency (I5), confidence range (I6), idempotency (I2, I12), PII redaction (I9), policy version pinning (I11), and automatic alert generation (I13). The invariants make the system's behaviour formally provable.

---

## 4. Technical Implementation

**Idempotency:** Call ingestion computes `SHA-256(call_id)` and checks for prior submissions. Duplicates return the existing record without reprocessing (I2, I12). Critical for retry-safe bulk ingest.

**Cross-database portability:** Custom `GUID` and `JSONText` SQLAlchemy `TypeDecorator` subclasses translate cleanly between SQLite (dev) and PostgreSQL (prod) without conditional code paths.

**No-Celery sync path:** `settings.use_celery` is computed from `CELERY_BROKER_URL`. When empty, the audit runs synchronously in the same request, making local development dependency-free.

**Lazy engine init:** The SQLAlchemy async engine is created on first use, not at module import. This allows unit tests to run without `asyncpg` installed.

**Pydantic v2 compliance:** All schemas use `model_config = ConfigDict(from_attributes=True)` and `id: UUID` (not `str`), eliminating `ResponseValidationError` from UUID coercion.

---

## 5. System Capabilities

- Ingest single or bulk call transcripts (up to 100 per request) via REST API
- Evaluate each transcript against 14 configurable policies across 6 violation categories
- Produce a risk score 0–100 with full per-violation breakdown and evidence
- Auto-generate compliance alerts for CRITICAL and HIGH-risk calls
- Support analyst feedback (correct / false positive / missed) for model improvement
- Allow reprocessing of any call with updated policies
- Provide real-time analytics: call volume, risk distribution, violation categories, agent performance league table
- Role-based access control: ADMIN, COMPLIANCE_ANALYST, VIEWER

---

## 6. Testing & Reliability

**74 unit tests, all passing.** Test suite runs in < 1 second (in-memory, no I/O).

| Module | Tests | Coverage |
|---|---|---|
| System invariants | 14 | I1–I14 formally verified |
| Policy engine | 20 | Rule firing, false negatives, edge cases |
| Risk engine | 22 | Formula correctness, band assignment, CRITICAL override |
| PII redaction | 18 | Card numbers, SSN, phone, email |

```bash
python -m pytest backend/tests/ -v   # all 74 pass
```

---

## 7. How to Run

- **Prerequisites:** Python 3.12+, Node.js 18+, Git
- **Windows one-click:** `git clone ... && cd VoiceGuard-AI && start_local.bat`
- **Manual:** See `README.md` → Installation section for step-by-step commands
- **Frontend:** `http://localhost:3001` | **API docs:** `http://localhost:8001/docs`
- **Docker (prod):** `docker-compose up -d` — no manual steps required

---

## 8. Challenge Requirements Addressed

| Requirement | Status |
|---|---|
| Detect policy violations in voice agent conversations | Implemented — 14 rules, 6 categories |
| Configurable, versioned policies | Implemented — Policy CRUD with version history |
| Transparent risk scoring with justification | Implemented — full score breakdown per call |
| Handle 100K+ calls/day | Implemented — Celery + Redis async workers |
| Idempotent call ingestion | Implemented — SHA-256 deduplication |
| Auditability and reproducibility | Implemented — deterministic engine, version pinning |
| PII protection | Implemented — redaction before storage |
| Analyst review workflow | Implemented — feedback API + alert dashboard |
| REST API with documentation | Implemented — 23 endpoints, OpenAPI/Swagger |
| Automated test coverage | Implemented — 74 tests, 14 invariants |

---

## 9. Demo Access

| Role | Email | Password |
|---|---|---|
| Admin | `admin@voiceguard.demo` | `Admin@12345` |
| Compliance Analyst | `analyst@voiceguard.demo` | `Analyst@12345` |
| Viewer | `viewer@voiceguard.demo` | `Viewer@12345` |

After seeding, 10 sample calls across all risk bands are available for demonstration. The dashboard shows live KPIs, charts, and a compliance alert for any CRITICAL-band call.
