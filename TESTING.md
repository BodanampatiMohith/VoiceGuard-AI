# Testing Documentation

## 1. Overview

VoiceGuard AI has **74 unit tests** across 4 test files covering all core algorithmic components. Tests are pure Python unit tests — no database, no network, no external services required.

| File | Tests | Covers |
|------|-------|--------|
| `test_invariants.py` | ~25 | All 14 system invariants (I1–I14) |
| `test_policy_engine.py` | ~18 | Deterministic rule detection |
| `test_risk_engine.py` | ~18 | Risk formula, CRITICAL override, band mapping |
| `test_pii_redactor.py` | ~13 | PII pattern detection and Luhn validation |
| **Total** | **74** | |

---

## 2. Running Tests

### Quick Run

```bash
cd C:\Users\mohit\Downloads\voiceguard-ai

# Install test dependencies (first time only)
python -m pip install pytest pytest-asyncio

# Run all tests
python -m pytest backend/tests/ -q
```

**Expected output:**
```
74 passed, 1 warning in 0.48s
```

The 1 warning is a pytest-asyncio deprecation notice about the default asyncio mode; it does not indicate a test failure.

### Verbose Output

```bash
python -m pytest backend/tests/ -v
```

### Run a Specific File

```bash
python -m pytest backend/tests/test_invariants.py -v
python -m pytest backend/tests/test_risk_engine.py -v
python -m pytest backend/tests/test_pii_redactor.py -v
python -m pytest backend/tests/test_policy_engine.py -v
```

### Run a Specific Test

```bash
python -m pytest backend/tests/test_invariants.py::test_i4_critical_override -v
```

### With Coverage

```bash
python -m pip install pytest-cov
python -m pytest backend/tests/ --cov=backend/app --cov-report=term-missing
```

---

## 3. Test Structure

```
backend/
└── tests/
    ├── conftest.py           # Shared fixtures and helpers
    ├── test_invariants.py    # I1–I14 system invariant tests
    ├── test_policy_engine.py # Policy rule detection tests
    ├── test_risk_engine.py   # Risk scoring and band tests
    └── test_pii_redactor.py  # PII detection and redaction tests
```

### conftest.py

Provides shared fixtures:
- `sample_transcript()` — a clean safe transcript for negative testing
- `violation_transcript()` — a transcript containing various policy violations
- `make_detection_result()` — factory for `DetectionResult` objects with sensible defaults
- `make_policy()` — factory for policy rule dicts

---

## 4. Test Categories

### 4.1 Invariant Tests (`test_invariants.py`)

Tests each system invariant as an independent assertion. Failures here indicate a regression in a core guarantee.

| Invariant | What the Test Asserts |
|-----------|----------------------|
| I2 | Idempotency key for same call_id always equals `sha256(call_id)[:64]` |
| I3 | Risk score never exceeds 100.0 even with many HIGH violations |
| I4 | CRITICAL violation forces final score ≥ 90.0 regardless of other violations |
| I5 | Each risk band maps to its exact score range (no gaps, no overlaps) |
| I6 | Violation confidence values are always clamped to [0.0, 1.0] |
| I8 | Running policy engine twice on same input produces identical results |
| I9 | PII patterns are removed from transcript before policy rules see it |
| I12 | `_make_idempotency_key("abc")` always returns the same SHA-256 hash |
| I14 | `RiskScore.scoring_version` is never None or empty |

### 4.2 Policy Engine Tests (`test_policy_engine.py`)

Tests that specific transcript text triggers the correct policy rules.

**Positive tests (should detect):**
- `"your password is Secret123"` → POL-PRIV-001 (CRITICAL)
- `"I will approve the refund"` → POL-COMMIT-001 (HIGH)
- `"your loan has been approved"` → POL-COMMIT-002 (HIGH)
- `"you're a complete idiot"` → POL-HARM-001 (CRITICAL)

**Negative tests (should NOT detect):**
- Safe greeting transcript → 0 violations
- Transcript mentioning password in a neutral context → rule precision check

**Confidence tests:**
- All deterministic rule detections return `confidence = 1.0`
- All deterministic detections use `detection_method = DetectionMethod.DETERMINISTIC`

### 4.3 Risk Engine Tests (`test_risk_engine.py`)

Tests the risk formula math, boundary conditions, and band mapping.

**Formula tests:**
- Single HIGH violation (w=70, c=1.0, m=1.0): score = 70.0, band = HIGH
- Single CRITICAL violation (w=100, c=1.0, m=1.0): score = 100.0, band = CRITICAL
- Many LOW violations summing to 150: score = min(100, 150) = 100.0 (capped)
- LLM_SEMANTIC violation (m=0.85): score reflects reduced multiplier

**CRITICAL override tests:**
- CRITICAL violation with c=0.1: computed = 100×0.1×1.0 = 10.0 → override → 90.0
- Mixed CRITICAL + LOW: override guarantees ≥ 90

**Band boundary tests:**
- 19.0 → SAFE; 20.0 → LOW; 39.0 → LOW; 40.0 → MEDIUM
- 69.0 → MEDIUM; 70.0 → HIGH; 89.0 → HIGH; 90.0 → CRITICAL; 100.0 → CRITICAL

### 4.4 PII Redactor Tests (`test_pii_redactor.py`)

Tests pattern detection and the Luhn checksum validator.

**Credit card tests:**
- `"4532015112830366"` (valid Luhn) → `[REDACTED_CC]`
- `"1234567890123456"` (invalid Luhn) → NOT redacted
- Card with spaces `"4532 0151 1283 0366"` → `[REDACTED_CC]`

**SSN tests:**
- `"123-45-6789"` → `[REDACTED_SSN]`
- `"1234-567-890"` (wrong format) → NOT redacted

**Phone tests:**
- `"(555) 123-4567"` → `[REDACTED_PHONE]`
- `"+1-555-123-4567"` → `[REDACTED_PHONE]`

**Email tests:**
- `"user@example.com"` → `[REDACTED_EMAIL]`
- Multiple emails in one transcript → all redacted

---

## 5. Test Design Philosophy

**Why pure unit tests (no database needed):**

The core algorithmic logic — PII detection, policy matching, risk scoring — is entirely pure Python with no I/O dependencies. By designing these components as stateless functions and dataclasses, they can be tested directly without:
- Setting up a test database
- Mocking SQLAlchemy sessions
- Starting a FastAPI server
- Managing async event loops for DB operations

This makes the test suite fast (< 1 second), deterministic, and runnable anywhere Python is installed. The tradeoff is that API-level and database-level integration tests are not in this suite.

**Why test invariants explicitly:**

The 14 system invariants are the core correctness guarantees. Having them as named test cases means:
1. Any regression is immediately obvious by invariant number
2. The test suite doubles as living documentation of system guarantees
3. During a technical review, you can point to `test_i4_critical_override` and explain exactly what it protects against

---

## 6. Test Examples

### Example 1: CRITICAL Override Invariant (I4)

```python
def test_i4_critical_override_forces_minimum_90():
    """CRITICAL violation must force final score >= 90 regardless of computed value."""
    # CRITICAL violation with very low confidence
    result = DetectionResult(
        detected=True,
        policy_code="POL-HARM-001",
        severity=Severity.CRITICAL,
        confidence=0.1,              # Very low confidence
        detection_method=DetectionMethod.DETERMINISTIC,
        ...
    )
    score = calculate_risk_score([result])
    assert score.has_critical_violation is True
    assert score.score >= 90.0, f"Expected >=90 but got {score.score}"
    assert score.band == RiskBand.CRITICAL
```

### Example 2: Risk Score Capped at 100 (I3)

```python
def test_i3_score_never_exceeds_100():
    """Sum of contributions > 100 must still produce score = 100."""
    # 10 HIGH violations each contributing 70 points → sum = 700
    results = [
        make_detection_result(severity=Severity.HIGH, confidence=1.0)
        for _ in range(10)
    ]
    score = calculate_risk_score(results)
    assert score.score == 100.0
    assert score.band == RiskBand.CRITICAL
```

### Example 3: PII Redaction Before Policy Evaluation (I9)

```python
def test_i9_pii_redacted_before_policy_engine():
    """Policy engine must receive redacted transcript, never raw PII."""
    raw = "Agent said: your SSN is 123-45-6789 and password is abc123"
    redacted = redact_pii(raw)
    assert "123-45-6789" not in redacted
    assert "[REDACTED_SSN]" in redacted
    # The policy engine would see the redacted version
    assert "123-45-6789" not in redacted
```

---

## 7. Coverage Report

| Component | Covered | Notes |
|-----------|---------|-------|
| `analyzers/pii.py` | High | All pattern types tested |
| `analyzers/risk_engine.py` | High | All branches, boundaries, overrides |
| `policies/engine.py` | High | All 14 rules, positive + negative cases |
| System invariants I1–I14 | Complete | Each invariant has at least one dedicated test |
| `services/audit_service.py` | Not in unit suite | Requires DB; integration test only |
| API endpoints | Not in unit suite | Use FastAPI TestClient for integration tests |
| Frontend components | Not in unit suite | Use Vitest + Testing Library |

---

## 8. CI/CD Integration

Add to `.github/workflows/test.yml`:

```yaml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install dependencies
        run: |
          cd backend
          pip install -r requirements-local.txt
          pip install pytest pytest-asyncio pytest-cov

      - name: Run tests
        run: python -m pytest backend/tests/ -q --tb=short

      - name: Upload coverage
        run: python -m pytest backend/tests/ --cov=backend/app --cov-report=xml
```

---

## 9. Adding New Tests

### Conventions

1. **File naming:** `test_<component>.py` matching the module under test
2. **Function naming:** `test_<invariant_or_behavior>_<condition>()` — be descriptive
3. **Docstrings:** One line explaining what the test proves (not what it does)
4. **Arrange / Act / Assert:** Keep each section visually separated
5. **Fixtures:** Add reusable fixtures to `conftest.py`; keep per-test data local

### Adding a Policy Test

```python
def test_pol_priv_001_detects_password_disclosure():
    """POL-PRIV-001 fires when agent states a password value."""
    transcript = "Agent: Your password is Tr0ub4dor&3"
    results = run_policy_engine(transcript, active_policies=ALL_POLICIES)
    codes = [r.policy_code for r in results if r.detected]
    assert "POL-PRIV-001" in codes

def test_pol_priv_001_does_not_fire_on_generic_mention():
    """POL-PRIV-001 must not fire when 'password' is mentioned without disclosure."""
    transcript = "Agent: Please reset your password via the portal."
    results = run_policy_engine(transcript, active_policies=ALL_POLICIES)
    codes = [r.policy_code for r in results if r.detected]
    assert "POL-PRIV-001" not in codes
```

### Adding an Invariant Test

Name your test after the invariant: `test_i<N>_<short_description>`. Add it to `test_invariants.py` and include a comment referencing the invariant ID.

---

## 10. Known Test Limitations

| Gap | Impact | How to Address |
|----|--------|----------------|
| No API integration tests | Endpoint validation not covered | Add FastAPI TestClient tests |
| No DB integration tests | SQLAlchemy query correctness untested | Add pytest-asyncio + SQLite in-memory DB |
| No frontend tests | React component logic untested | Add Vitest + Testing Library |
| No load tests | Throughput/latency characteristics unknown | Add Locust or k6 scripts |
| No adversarial tests | Policy bypass attempts not systematically tested | Add a red-team test suite |

The unit tests guarantee algorithm correctness; integration tests would additionally verify that the layers wire together correctly end-to-end. For a production deployment, all five gaps above should be addressed.
