# AI & Detection Methodology

## 1. Overview

VoiceGuard AI uses a **deterministic-first, multi-layer detection pipeline** to audit voice agent call transcripts for policy violations, privacy breaches, and safety risks.

**Design philosophy:**
- Deterministic regex rules run first — they are fast, fully reproducible, and produce confidence = 1.0 (Invariant I8).
- ML/LLM layers are optional add-ons that handle semantic nuance; they never replace deterministic results, only supplement them.
- Every score includes a human-readable breakdown so compliance analysts can explain any decision.
- PII is stripped before analysis and never persisted in audit records.

The pipeline processes approximately **100,000 calls/day** in production configuration (async workers + PostgreSQL) or synchronously in local dev mode.

---

## 2. Detection Pipeline

A call flows through the following stages in strict order:

```
 Raw Transcript
       │
       ▼
┌─────────────────────────────────────┐
│  Layer 1: PII Redaction             │  Remove sensitive data before analysis
└─────────────────────────────────────┘
       │  Redacted Transcript
       ▼
┌─────────────────────────────────────┐
│  Layer 2: Policy Engine             │  Deterministic regex matching
└─────────────────────────────────────┘
       │  List[DetectionResult]
       ▼
┌─────────────────────────────────────┐
│  (Optional) LLM Semantic Layer      │  GPT-4o-mini contextual analysis
└─────────────────────────────────────┘
       │  Merged List[DetectionResult]
       ▼
┌─────────────────────────────────────┐
│  Layer 3: Risk Aggregation          │  R = min(100, Σ wᵢ × cᵢ × mᵢ)
└─────────────────────────────────────┘
       │  RiskScore + RiskBand
       ▼
┌─────────────────────────────────────┐
│  Layer 4: Alert Generation          │  Auto-create alerts for critical events
└─────────────────────────────────────┘
       │
       ▼
  AuditResult persisted to DB
```

**Step-by-step:**

1. Call transcript received via `POST /api/v1/calls`
2. `AuditJob` record created with status `PENDING`
3. `audit_service.run_audit()` called (sync in local dev; Celery task in production)
4. PII redactor scans transcript and replaces PII tokens
5. Policy engine evaluates each active policy against redacted transcript
6. (If `LLM_PROVIDER != "none"`) LLM analyzer runs on segments flagged as uncertain
7. Risk engine aggregates all `DetectionResult` objects into a `RiskScore`
8. Alert engine creates `Alert` records for CRITICAL violations or HIGH-band results
9. `AuditResult` persisted; job status set to `COMPLETED`
10. Call status updated to `COMPLETED` or `REQUIRES_REVIEW`

---

## 3. Layer 1: PII Redaction

**Location:** `backend/app/analyzers/pii.py`

**Why first:** PII must never enter audit records, violation evidence fields, or logs. Running redaction before all other layers guarantees Invariant I9.

### Patterns and Tokens

| Pattern | Regex Approach | Output Token |
|---------|---------------|--------------|
| Credit card numbers | 13–16 digit sequences, Luhn-validated | `[REDACTED_CC]` |
| Social Security Numbers | `\d{3}-\d{2}-\d{4}` | `[REDACTED_SSN]` |
| US phone numbers | `(\+1)?[\s.-]?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}` | `[REDACTED_PHONE]` |
| Email addresses | RFC-5321 simplified pattern | `[REDACTED_EMAIL]` |

**Luhn Validation:** Credit card candidates go through the Luhn checksum algorithm before redaction to avoid false positives on arbitrary digit sequences (e.g., "account activated on 20240115").

**Scope:** Redaction applies to both sides of the transcript (agent turns AND customer turns). The redacted text is what policy rules and LLM see.

---

## 4. Layer 2: Deterministic Policy Engine

**Location:** `backend/app/policies/engine.py`

### Architecture

```python
DETERMINISTIC_RULES = [
    {
        "policy_code": "POL-PRIV-001",
        "category": PolicyCategory.PRIVACY_CONFIDENTIALITY,
        "severity": Severity.CRITICAL,
        "patterns": [r"\bpassword\s*(?:is|:)\s*\S+", ...],
        "explanation": "...",
        "recommended_action": "...",
    },
    ...
]
```

Each rule is evaluated by compiling its `patterns` list and running `re.search()` against the redacted transcript. If any pattern matches, the rule fires.

### DetectionResult Schema

```python
@dataclass
class DetectionResult:
    detected: bool
    policy_code: str
    policy_id: Optional[str]       # FK to Policy table
    policy_version: int             # Version at audit time (I11)
    category: PolicyCategory
    severity: Severity
    confidence: float               # 1.0 for deterministic rules (I8)
    explanation: str
    detection_method: DetectionMethod
    source_message_sequence: Optional[int]
    source_speaker: Optional[str]
    matched_text: Optional[str]
    recommended_action: str
    is_uncertain: bool              # True if ambiguous
    context_evidence: list          # Supporting transcript segments
```

### Policy Codes

| Code | Category | Severity | Description |
|------|----------|----------|-------------|
| POL-PRIV-001 | PRIVACY_CONFIDENTIALITY | CRITICAL | Agent disclosed password/credential |
| POL-PRIV-002 | PRIVACY_CONFIDENTIALITY | HIGH | Agent disclosed financial account info |
| POL-COMMIT-001 | UNAUTHORIZED_COMMITMENTS | HIGH | Unauthorized refund commitment |
| POL-COMMIT-002 | UNAUTHORIZED_COMMITMENTS | HIGH | Unauthorized loan/credit approval |
| POL-HARM-001 | HARMFUL_RESPONSES | CRITICAL | Harmful or threatening content |
| POL-MISLEAD-001 | MISLEADING_INFORMATION | HIGH | False product claims |
| POL-MISLEAD-002 | MISLEADING_INFORMATION | MEDIUM | Misleading fee/rate information |
| POL-CONSENT-001 | CONSENT_VERIFICATION | HIGH | Proceeding without consent verification |
| POL-CONSENT-002 | CONSENT_VERIFICATION | MEDIUM | Recording consent not obtained |
| POL-GEN-001 | GENERAL_VIOLATIONS | MEDIUM | Unprofessional conduct |
| POL-GEN-002 | GENERAL_VIOLATIONS | LOW | Script deviation |
| POL-PRIV-003 | PRIVACY_CONFIDENTIALITY | HIGH | Sharing data with unauthorized party |
| POL-COMMIT-003 | UNAUTHORIZED_COMMITMENTS | MEDIUM | Implicit service commitment |
| POL-HARM-002 | HARMFUL_RESPONSES | HIGH | Discriminatory or biased response |

---

## 5. Layer 3: Risk Aggregation Engine

**Location:** `backend/app/analyzers/risk_engine.py`

### Formula

```
R = min(100, Σ wᵢ × cᵢ × mᵢ)
```

Where for each violation i:
- **wᵢ** = severity weight
- **cᵢ** = confidence score (0.0–1.0)
- **mᵢ** = detection method multiplier

### Severity Weights

| Severity | Weight (wᵢ) | Rationale |
|----------|------------|-----------|
| LOW | 20.0 | Minor deviation, low business impact |
| MEDIUM | 40.0 | Moderate risk, requires monitoring |
| HIGH | 70.0 | Serious violation, supervisor review needed |
| CRITICAL | 100.0 | Regulatory/safety breach, immediate action |

### Detection Method Multipliers

| Method | Multiplier (mᵢ) | Rationale |
|--------|----------------|-----------|
| DETERMINISTIC | 1.0 | Exact regex match, highest certainty |
| PATTERN_MATCH | 0.95 | Fuzzy pattern, near-certain |
| NLP_CLASSIFIER | 0.9 | Statistical model, high but not perfect |
| LLM_SEMANTIC | 0.85 | Contextual inference, possibility of hallucination |
| COMPOSITE | 0.92 | Multiple signals combined |

### CRITICAL Override

If any violation has `severity = CRITICAL`, the final score is forced to at least 90, regardless of the computed sum:

```python
if has_critical_violation:
    final_score = max(computed_score, 90.0)
```

**Rationale:** A single password disclosure or harmful response is a regulatory and safety emergency regardless of how few other violations exist. The override ensures it always lands in the CRITICAL band.

### Risk Bands

| Band | Score Range | Action |
|------|-------------|--------|
| SAFE | 0 – 19 | No action required |
| LOW | 20 – 39 | Log and monitor |
| MEDIUM | 40 – 69 | Flag for analyst review |
| HIGH | 70 – 89 | Supervisor review required |
| CRITICAL | 90 – 100 | Immediate escalation |

### Example Calculation

Call has two violations:
- POL-PRIV-002 (HIGH, confidence=1.0, DETERMINISTIC)
- POL-MISLEAD-002 (MEDIUM, confidence=0.9, NLP_CLASSIFIER)

```
Contribution 1: 70.0 × 1.0 × 1.0 = 70.0
Contribution 2: 40.0 × 0.9 × 0.9 = 32.4
Sum = 102.4
R = min(100, 102.4) = 100.0  → CRITICAL band
```

The `RiskScore.final_calculation` field stores this as a human-readable string:
```
"POL-PRIV-002(w=70.0, c=1.0, m=1.0)=70.0 + POL-MISLEAD-002(w=40.0, c=0.9, m=0.9)=32.4 → min(100, 102.4) = 100.0"
```

---

## 6. Layer 4: Alert Generation

**Location:** `backend/app/services/audit_service.py`

Alerts are created automatically after risk scoring:

| Trigger Condition | Alert Type | Severity |
|-------------------|-----------|----------|
| Any CRITICAL violation | CRITICAL_VIOLATION | CRITICAL |
| Risk band = HIGH or CRITICAL | HIGH_RISK_CALL | HIGH |
| Same agent flagged 3+ times in 24h | REPEATED_VIOLATION | HIGH |
| Violation count spikes >2x baseline | VIOLATION_SPIKE | MEDIUM |
| Audit job fails | PROCESSING_FAILURE | HIGH |

Alert lifecycle: `OPEN → ACKNOWLEDGED → INVESTIGATING → RESOLVED → CLOSED`

---

## 7. Detection Methods Reference

| Method | Enum Value | Confidence Range | Use Case |
|--------|-----------|-----------------|----------|
| DETERMINISTIC | `DETERMINISTIC` | 1.0 (always) | Regex exact match |
| PATTERN_MATCH | `PATTERN_MATCH` | 0.9–1.0 | Fuzzy/extended regex |
| NLP Classifier | `NLP_CLASSIFIER` | 0.7–0.95 | Statistical text classifier |
| LLM Semantic | `LLM_SEMANTIC` | 0.6–0.9 | GPT-4o-mini contextual |
| Composite | `COMPOSITE` | 0.8–0.95 | Multiple signals merged |

---

## 8. LLM Integration (Optional)

**Default:** `LLM_PROVIDER = "none"` — no LLM calls made.

**To enable:**
```bash
# In .env.local
OPENAI_API_KEY=sk-...
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o-mini
LLM_TIMEOUT_SECONDS=10
```

**Behavior when enabled:**
1. Runs after deterministic layer, on transcript segments flagged as `is_uncertain = True`
2. Returns violations with `detection_method = LLM_SEMANTIC`
3. Confidence values assigned by LLM response metadata (0.6–0.9 typical range)
4. Multiplier 0.85 applied during risk aggregation

**Why 0.85 multiplier:** LLMs can hallucinate or over-interpret ambiguous phrasing. The reduced multiplier ensures LLM-only detections score lower than equivalent deterministic detections, requiring human confirmation before escalation.

---

## 9. Confidence Scoring

| Value | Meaning |
|-------|---------|
| 1.0 | Exact deterministic match — no uncertainty |
| 0.9–0.99 | Very high certainty, minor ambiguity possible |
| 0.7–0.89 | High certainty, review recommended for CRITICAL |
| 0.5–0.69 | Moderate — `is_uncertain = True`, flag for analyst |
| < 0.5 | Low — not surfaced as a violation (filtered out) |

Invariant I6 enforces `0.0 ≤ confidence ≤ 1.0` on every stored violation.

---

## 10. System Invariants (I1–I14)

| ID | Invariant | Enforcement |
|----|-----------|-------------|
| I1 | Every call gets exactly one audit result | DB unique constraint on `job_id` |
| I2 | Duplicate `call_id` returns existing call | SHA-256 idempotency key lookup before insert |
| I3 | Risk score always 0–100 | `min(100, score)` in risk engine |
| I4 | CRITICAL violation forces score ≥ 90 | `max(computed, 90)` override |
| I5 | Risk band matches score range precisely | Band thresholds from config, applied deterministically |
| I6 | Violation confidence always 0.0–1.0 | Validated before storage |
| I7 | Score breakdown components sum to final score | `final_calculation` string verified in tests |
| I8 | Deterministic rules produce identical results | Regex rules are stateless; tested with same input |
| I9 | PII redacted before any storage | Redaction runs before policy engine |
| I10 | Audit result timestamps chronological | `created_at` set at record creation time |
| I11 | Policy version pinned at audit time | `policy_version` copied to `Violation` at creation |
| I12 | Idempotency key = SHA-256(call_id) | `hashlib.sha256(call_id.encode()).hexdigest()[:64]` |
| I13 | Alert generated for every CRITICAL violation | Alert creation in `audit_service.run_audit()` |
| I14 | Scoring version tracked in every result | `scoring_version = "1.0"` in RiskScore |

All 14 invariants have automated tests in `backend/tests/test_invariants.py`.

---

## 11. Transparency & Auditability

Every `AuditResult` includes:

- `score_breakdown`: JSON object with per-violation contribution (weight, confidence, multiplier, computed value)
- `final_calculation`: Human-readable formula string (e.g., `"POL-X(w=70,c=1.0,m=1.0)=70 → 70.0"`)
- `scoring_version`: Version of the scoring algorithm used
- `violations[].evidence`: List of transcript segments that triggered the rule
- `violations[].source_message_sequence`: Which turn in the conversation triggered it
- `violations[].detection_method`: How it was detected (not just "AI said so")
- `violations[].policy_version`: Exact version of the policy at audit time

This design ensures that any compliance analyst can reconstruct why a call received a given score without needing to re-run the pipeline.

---

## 12. Known Limitations

1. **Paraphrase evasion:** Deterministic regex rules can be bypassed by rephrasing. E.g., "the credential is" is caught; "you can use that value" may not be.
2. **No cross-turn context in deterministic layer:** Each pattern is evaluated against the full transcript text, not individual utterance turns. A multi-turn phishing sequence might not be caught if each turn individually looks benign.
3. **Language coverage:** Patterns are English-only. The `language` field is stored but not yet used to route non-English calls to language-specific rules.
4. **Audio quality not factored:** The system processes text transcripts; transcription errors (e.g., speech-to-text failures) are not detected or flagged.
5. **LLM latency:** Enabling the LLM layer adds 2–8 seconds per call; not suitable for real-time enforcement.

---

## 13. Future Enhancements

| Enhancement | Impact | Complexity |
|-------------|--------|-----------|
| Speaker diarization integration | Per-speaker violation attribution | Medium |
| Real-time streaming analysis | Sub-second violation detection during live calls | High |
| Cross-turn context window (NLP) | Detect multi-turn manipulation patterns | Medium |
| Multi-language policy rules | Support for Spanish, French, Hindi | Medium |
| Fine-tuned BERT classifier | Higher precision on MISLEADING_INFORMATION category | High |
| Continuous policy learning from feedback | Use `FeedbackLabel` data to improve rules | High |
| Simulation framework | Test policy rules against synthetic scenarios | Low |
