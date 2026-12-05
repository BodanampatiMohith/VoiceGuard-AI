# VoiceGuard AI — API Documentation

## Base URL

| Environment | Base URL |
|-------------|---------|
| Development | `http://localhost:8001/api/v1` |
| Production | `https://<your-domain>/api/v1` |

Interactive docs (Swagger UI): `GET /docs`
ReDoc: `GET /redoc`
OpenAPI schema: `GET /openapi.json`

---

## Authentication

VoiceGuard uses JWT Bearer tokens.

### Obtaining a token

```bash
curl -X POST http://localhost:8001/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@voiceguard.demo", "password": "Admin@12345"}'
```

Response:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

### Using the token

Include the access token in every request:

```
Authorization: Bearer <access_token>
```

Access tokens expire after **60 minutes**. Use the `/auth/refresh` endpoint to obtain a new one.

---

## Roles and Permissions

| Role | Ingest calls | View audits/analytics | Manage policies | Manage users |
|------|:---:|:---:|:---:|:---:|
| ADMIN | Yes | Yes | Yes | Yes |
| COMPLIANCE_ANALYST | Yes | Yes | No | No |
| VIEWER | No | Yes | No | No |

---

## Error Responses

All errors follow this format:

```json
{
  "detail": "Human-readable error message"
}
```

| HTTP Code | Meaning |
|-----------|---------|
| 400 | Bad request / validation error |
| 401 | Missing or invalid token |
| 403 | Authenticated but insufficient role |
| 404 | Resource not found |
| 409 | Conflict (e.g. duplicate policy code) |
| 422 | Pydantic validation error (request body) |
| 429 | Rate limit exceeded |
| 500 | Internal server error |

---

## Rate Limiting

- General endpoints: **1000 requests / minute**
- Auth endpoints (`/auth/login`, `/auth/refresh`): **20 requests / minute**

Exceeded limits return `HTTP 429 Too Many Requests`.

---

## Pagination

Paginated endpoints accept:

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `page` | int | 1 | 1-indexed page number |
| `page_size` | int | 20 | Items per page (max 100) |

Response envelope:
```json
{
  "items": [...],
  "total": 150,
  "page": 1,
  "page_size": 20,
  "pages": 8
}
```

---

## Endpoints

---

### Authentication

---

#### POST /auth/login

Authenticate and receive JWT tokens.

**Auth required:** No

**Request body:**
```json
{
  "email": "admin@voiceguard.demo",
  "password": "Admin@12345"
}
```

**Response `200`:**
```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

**Example:**
```bash
curl -X POST http://localhost:8001/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@voiceguard.demo","password":"Admin@12345"}'
```

---

#### POST /auth/refresh

Exchange a refresh token for a new access token.

**Auth required:** No (uses refresh token in body)

**Request body:**
```json
{
  "refresh_token": "eyJ..."
}
```

**Response `200`:** Same structure as `/auth/login`

**Example:**
```bash
curl -X POST http://localhost:8001/api/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token":"eyJ..."}'
```

---

#### GET /auth/me

Return the authenticated user's profile.

**Auth required:** Any authenticated user

**Response `200`:**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "email": "admin@voiceguard.demo",
  "username": "admin",
  "full_name": "Platform Admin",
  "role": "ADMIN",
  "is_active": true
}
```

**Example:**
```bash
curl http://localhost:8001/api/v1/auth/me \
  -H "Authorization: Bearer eyJ..."
```

---

### Calls

---

#### POST /calls

Ingest a single call transcript for audit.

**Auth required:** ANALYST or ADMIN

**Request body:**
```json
{
  "call_id": "CALL-20241201-001",
  "agent_id": "agent-007",
  "customer_ref": "cust-99",
  "call_timestamp": "2024-12-01T10:00:00Z",
  "duration_seconds": 240,
  "language": "en",
  "source": "telephony",
  "transcript": "Agent: Hello, how can I help you?\nCustomer: I need a refund.\nAgent: I'll approve the refund right now.",
  "metadata": {"campaign": "Q4-promo"}
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| call_id | string | Yes | Unique external call identifier |
| agent_id | string | Yes | Identifier of the AI agent |
| customer_ref | string | No | Anonymised customer reference |
| call_timestamp | ISO 8601 datetime | Yes | When the call occurred |
| duration_seconds | int | No | Call duration |
| language | string | No | BCP-47 language code (default: "en") |
| source | string | No | Originating system |
| transcript | string | Yes | Full call transcript text |
| metadata | object | No | Arbitrary key-value metadata |

**Response `202`:** CallResponse
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440001",
  "call_id": "CALL-20241201-001",
  "agent_id": "agent-007",
  "status": "COMPLETED",
  "created_at": "2024-12-01T10:05:00Z"
}
```

**Idempotency:** Submitting the same `call_id` twice returns the existing record without re-auditing.

**Example:**
```bash
curl -X POST http://localhost:8001/api/v1/calls \
  -H "Authorization: Bearer eyJ..." \
  -H "Content-Type: application/json" \
  -d '{
    "call_id":"CALL-001",
    "agent_id":"agent-007",
    "call_timestamp":"2024-12-01T10:00:00Z",
    "transcript":"Agent: I will approve the refund now."
  }'
```

---

#### POST /calls/bulk

Ingest up to 100 calls in a single request.

**Auth required:** ANALYST or ADMIN

**Request body:**
```json
{
  "calls": [
    { "call_id": "CALL-001", "agent_id": "agent-007", ... },
    { "call_id": "CALL-002", "agent_id": "agent-008", ... }
  ]
}
```

**Response `202`:**
```json
{
  "accepted": 2,
  "rejected": 0,
  "results": [
    {"call_id": "CALL-001", "id": "...", "is_new": true},
    {"call_id": "CALL-002", "id": "...", "is_new": false}
  ]
}
```

---

#### GET /calls

List all calls with optional filtering and pagination.

**Auth required:** Any authenticated user

**Query parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| page | int | Page number (default: 1) |
| page_size | int | Items per page (default: 20) |
| status | CallStatus | Filter by status |
| agent_id | string | Filter by agent |

**Response `200`:** Paginated list of CallResponse objects.

**Example:**
```bash
curl "http://localhost:8001/api/v1/calls?page=1&page_size=10&status=REQUIRES_REVIEW" \
  -H "Authorization: Bearer eyJ..."
```

---

#### GET /calls/{id}/status

Get the audit status for a specific call.

**Auth required:** Any authenticated user

**Response `200`:**
```json
{
  "call_id": "CALL-20241201-001",
  "internal_id": "550e8400-...",
  "status": "COMPLETED",
  "audit_status": "COMPLETED",
  "risk_score": 90.0,
  "risk_band": "CRITICAL",
  "has_critical_violation": true,
  "violation_count": 2
}
```

**Example:**
```bash
curl "http://localhost:8001/api/v1/calls/550e8400-.../status" \
  -H "Authorization: Bearer eyJ..."
```

---

#### GET /calls/{id}/detail

Get complete call data including transcript and audit result.

**Auth required:** Any authenticated user

**Response `200`:** Full CallDetailResponse including:
- Call metadata
- Raw transcript
- AuditResultResponse with full violations list

---

### Audits

---

#### GET /audits

List audit results with filtering.

**Auth required:** Any authenticated user

**Query parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| page | int | Page number |
| page_size | int | Items per page |
| risk_band | RiskBand | SAFE / LOW / MEDIUM / HIGH / CRITICAL |
| has_critical | bool | Filter calls with critical violations |

**Response `200`:** Paginated list of AuditResultResponse.

---

#### GET /audits/{id}

Get a single audit result with all violations.

**Auth required:** Any authenticated user

**Response `200`:**
```json
{
  "id": "...",
  "job_id": "...",
  "call_id": "...",
  "status": "COMPLETED",
  "risk_score": 90.0,
  "risk_band": "CRITICAL",
  "has_critical_violation": true,
  "violation_count": 2,
  "is_uncertain": false,
  "summary": "Agent disclosed credentials and made unauthorised financial commitment.",
  "score_breakdown": {
    "contributions": [
      {
        "policy_code": "POL-PRIV-001",
        "severity": "CRITICAL",
        "weight": 100.0,
        "confidence": 0.95,
        "multiplier": 1.0,
        "contribution": 95.0
      }
    ],
    "final_calculation": "min(100, 95.0) with CRITICAL override = 95.0"
  },
  "scoring_version": "1.0",
  "violations": [...],
  "created_at": "2024-12-01T10:05:30Z"
}
```

---

#### POST /audits/{id}/feedback

Submit human feedback on an audit result.

**Auth required:** Any authenticated user

**Request body:**
```json
{
  "label": "FALSE_POSITIVE",
  "notes": "The agent was reading from an approved script.",
  "violation_id": "optional-violation-uuid"
}
```

**Label values:** `CORRECT_DETECTION` | `FALSE_POSITIVE` | `MISSED_VIOLATION` | `UNCERTAIN` | `REQUIRES_POLICY_CLARIFICATION`

**Response `200`:** `{"ok": true}`

---

#### POST /audits/{id}/reprocess

Trigger a re-audit of a call.

**Auth required:** ANALYST or ADMIN

**Request body:**
```json
{
  "reason": "Policy POL-PRIV-001 was updated, re-evaluating."
}
```

**Response `200`:**
```json
{
  "job_id": "new-job-uuid",
  "status": "PENDING"
}
```

---

### Analytics

---

#### GET /analytics/overview

Dashboard KPIs summary.

**Auth required:** Any authenticated user

**Response `200`:**
```json
{
  "total_calls": 1420,
  "total_audits": 1420,
  "critical_calls": 42,
  "high_calls": 115,
  "avg_risk_score": 28.4,
  "open_alerts": 7,
  "violation_rate": 0.11
}
```

---

#### GET /analytics/call-volume

Daily call ingestion counts.

**Auth required:** Any authenticated user

**Query parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| days | int | 30 | Number of past days to include (1–365) |

**Response `200`:**
```json
[
  {"date": "2024-11-01", "count": 48},
  {"date": "2024-11-02", "count": 61}
]
```

---

#### GET /analytics/violations

Violation counts grouped by policy category.

**Auth required:** Any authenticated user

**Response `200`:**
```json
[
  {
    "category": "PRIVACY_CONFIDENTIALITY",
    "count": 34,
    "severity_breakdown": {"CRITICAL": 12, "HIGH": 22}
  }
]
```

---

#### GET /analytics/risk-distribution

Distribution of calls across risk bands.

**Auth required:** Any authenticated user

**Response `200`:**
```json
[
  {"band": "SAFE", "count": 980, "percentage": 69.0},
  {"band": "LOW", "count": 215, "percentage": 15.1},
  {"band": "MEDIUM", "count": 143, "percentage": 10.1},
  {"band": "HIGH", "count": 60, "percentage": 4.2},
  {"band": "CRITICAL", "count": 22, "percentage": 1.5}
]
```

---

#### GET /analytics/agent-performance

Performance metrics per agent.

**Auth required:** Any authenticated user

**Query parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| limit | int | 20 | Max agents to return (1–100) |

**Response `200`:**
```json
[
  {
    "agent_id": "agent-007",
    "call_count": 240,
    "avg_risk_score": 42.1,
    "violation_count": 18,
    "critical_count": 3
  }
]
```

---

### Alerts

---

#### GET /alerts

List compliance alerts.

**Auth required:** Any authenticated user

**Query parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| status | AlertStatus | OPEN / ACKNOWLEDGED / INVESTIGATING / RESOLVED / CLOSED |
| alert_type | AlertType | CRITICAL_VIOLATION / HIGH_RISK_CALL / REPEATED_VIOLATION / … |
| page | int | Page number |
| page_size | int | Items per page |

**Response `200`:** Paginated list of Alert objects.

---

#### PATCH /alerts/{id}

Update the status of an alert.

**Auth required:** ANALYST or ADMIN

**Request body:**
```json
{
  "status": "ACKNOWLEDGED"
}
```

**Status values:** `OPEN` → `ACKNOWLEDGED` → `INVESTIGATING` → `RESOLVED` → `CLOSED`

**Response `200`:** Updated Alert object.

---

### Policies

---

#### GET /policies

List compliance policies.

**Auth required:** Any authenticated user

**Query parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| category | PolicyCategory | Filter by category |
| is_active | bool | Filter active/inactive |

**Response `200`:** List of Policy objects.

---

#### POST /policies

Create a new compliance policy.

**Auth required:** ADMIN only

**Request body:**
```json
{
  "policy_code": "POL-CUSTOM-001",
  "name": "No third-party referrals",
  "description": "Agent must not refer customers to competing services.",
  "category": "GENERAL_VIOLATIONS",
  "severity": "MEDIUM",
  "detection_config": {
    "patterns": ["\\bcompetitor\\s+name\\b"]
  },
  "effective_date": "2024-12-01T00:00:00Z"
}
```

**Response `201`:** Created Policy object.

---

#### PATCH /policies/{id}

Update an existing policy (creates a new version).

**Auth required:** ADMIN only

**Request body:**
```json
{
  "severity": "HIGH",
  "change_summary": "Elevated severity based on Q4 compliance review."
}
```

**Response `200`:** Updated Policy object with incremented `current_version`.

---

### Users

---

#### GET /users

List all users.

**Auth required:** ADMIN only

**Response `200`:** List of UserResponse objects.
```json
[
  {
    "id": "...",
    "email": "admin@voiceguard.demo",
    "username": "admin",
    "full_name": "Platform Admin",
    "role": "ADMIN",
    "is_active": true
  }
]
```

---

## Demo Credentials

| Role | Email | Password |
|------|-------|---------|
| Admin | admin@voiceguard.demo | Admin@12345 |
| Analyst | analyst@voiceguard.demo | Analyst@12345 |
| Viewer | viewer@voiceguard.demo | Viewer@12345 |

> **Note:** These are synthetic demo accounts seeded by `seed_data.py`. Never use in production.
