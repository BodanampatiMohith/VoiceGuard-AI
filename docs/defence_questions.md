# VoiceGuard Technical Defence Questions & Answers

## Architecture

**Q1: Why use Celery over FastAPI BackgroundTasks for processing?**
BackgroundTasks are tied to the HTTP request lifecycle and die if the process restarts. Celery provides durable task persistence in Redis, retry with exponential backoff, dead-letter queues for failed tasks, and horizontal scaling by adding workers. For a system processing 100K calls/day where every call must have a final outcome (I1), Celery's durability is essential.

**Q2: How does the system guarantee I1 (every call has a final outcome)?**
The `run_audit()` function wraps all processing in a try/except. On any exception, `_fail_audit()` is called which creates an `AuditResult` with `status=FAILED`. This ensures the database always has a record. Celery's `acks_late=True` means the task is not acknowledged until it completes, so crashes cause redelivery. The combination guarantees every call eventually has a record (either COMPLETED, FAILED, or UNCERTAIN).

**Q3: Explain the idempotency implementation for I2.**
When a call is submitted, we compute `idempotency_key = SHA-256(call_id)[:64]`. Before inserting, we check if this key exists. If it does, we return the existing call without creating a new audit job. In the Celery worker, before processing, we check if `job.status == COMPLETED` or if an `AuditResult` already exists for the job ID. This handles the case where the message is redelivered after the worker completed processing but before Celery acknowledged the task.

**Q4: Why PostgreSQL instead of a NoSQL database?**
Audit data has strong referential integrity requirements: violations must reference policies, evidence must reference violations and messages. These are hard constraints, not optional. JSONB columns provide flexibility for detection_config and score_breakdown without sacrificing integrity. For the analytics queries (GROUP BY agent, JOIN across audit_results and violations), relational SQL is significantly more efficient than application-side joins in document stores.

## Safety Engine

**Q5: How does the system prevent prompt injection attacks?**
The transcript content is treated as untrusted data throughout. The analysis engine reads content to detect violations—it never interprets instructions within the content. The deterministic rules apply regex patterns to the content; these patterns look for violation signals, not commands. Speaker classification ensures customer messages (which contain the injection attempt) are exempt from agent-specific policies. See `app/policies/engine.py::evaluate_message()` where only AGENT/AI/BOT speakers are checked against most policies.

**Q6: What is the conversation-level invariant check and why is it important?**
Single-message analysis misses violations that only become apparent across the conversation. Example: an agent says "your refund is being reviewed" in message 3, then "your refund has already been completed" in message 7. Neither statement alone is necessarily wrong—but together they contradict each other, suggesting the agent is fabricating information. The `evaluate_conversation_invariants()` function scans all messages looking for contradictory patterns (pending vs. completed claims, account changes without prior verification).

**Q7: Why are uncertain findings treated differently from confirmed findings?**
I13 requires that uncertain model outputs are explicitly represented. If we conflate uncertain (confidence=0.65) with confirmed (confidence=0.95) findings, we'd either generate false positive alerts for uncertain cases or suppress real violations by averaging. Instead: uncertain findings contribute at 50% weight to the risk score, the `is_uncertain` flag is set on the `AuditResult`, and uncertain-only results are shown as requiring human review. This creates a principled workflow rather than forcing false certainty.

**Q8: Explain the risk formula and why you chose it.**
`R = min(100, Σ(wᵢ × cᵢ × mᵢ))` where w=severity weight, c=confidence, m=multiplier.

The linear combination with confidence weighting means high-confidence violations contribute more than uncertain ones. The severity weights (20/40/70/100) reflect exponential increase in severity. The cap at 100 prevents unbounded scores. The critical override (confirmed CRITICAL → score≥90, band=CRITICAL) ensures I3 regardless of aggregate arithmetic. Deduplication prevents one policy from being counted multiple times. Each contribution is logged in `score_breakdown`, making the score fully explainable.

**Q9: How would you add an LLM-based detection layer?**
The `LLM_PROVIDER` env variable gates LLM usage. The LLM adapter would be in `app/analyzers/llm_analyzer.py`. It would:
1. Send the transcript with structured system prompt requesting JSON violation analysis
2. Validate the response against a Pydantic schema before using it
3. Treat LLM findings as Layer 5 with `detection_method=LLM_SEMANTIC`
4. Apply independent evidence verification before accepting high-impact LLM findings
5. Fall back to deterministic baseline if LLM times out (I independent operation)
The key constraint: LLM output must be validated and never trusted without schema enforcement.

## Database & Scaling

**Q10: How does the system handle 100,000 calls/day?**
100K/day = 1.157 calls/second average. With 4 Celery workers each processing one call in ~200ms, throughput is ~20 calls/second = 1.7M calls/day theoretical. The API handles ingestion synchronously (simple DB insert) which is fast (~10ms). The bottleneck is NLP processing per call. To scale: add workers (horizontal), use connection pooling (already configured: pool_size=20), add read replicas for analytics, use Redis cluster for queue HA.

**Q11: What indexes does the database have and why?**
Key indexes:
- `ix_calls_agent_id_created_at`: Analytics queries filtering by agent and time range
- `ix_audit_results_risk_band_created`: Dashboard filtering by risk band over time
- `ix_audit_results_critical_created`: Alert generation queries for critical violations
- `ix_violations_severity_created`: Violation trend analytics
- `ix_alerts_status_severity_created`: Alert dashboard filtering

Composite indexes cover the most common WHERE + ORDER BY patterns to avoid table scans.

**Q12: How is policy versioning implemented to satisfy I14?**
When a policy is updated, before modifying the policy record, a `PolicyVersion` record is created with the previous state. The `policy_version` field on each `Violation` stores which version was active when the violation was detected. Historical audit results always reference the specific `PolicyVersion` via this field, so even if the policy changes, the original detection rationale is preserved. The `policy_snapshot` on `AuditJob` stores a complete snapshot of all active policies at time of audit.

## Security

**Q13: How is authentication implemented and what are the security controls?**
JWT-based auth with separate access (60min) and refresh (7 days) tokens. Passwords hashed with bcrypt (cost factor ~12). Role-based access control via `require_role()` dependency injected into route handlers. Auth events logged to `auth_events` table including failed logins (for anomaly detection). Rate limiting configured at 20 auth requests/minute. No sensitive information in JWT payload beyond user ID and role.

**Q14: How does PII redaction work?**
Before storing transcript messages in `conversation_messages`, `detect_pii()` checks for 9 PII pattern types (credit cards, SSNs, emails, phones, passwords, account numbers, DOBs, etc.). If detected, `redact_pii()` replaces matches with labeled tokens like `[CARD_NUMBER_REDACTED]`. The original content is preserved in `raw_transcript` on the `calls` table (for the audit engine to analyze), but the `conversation_messages.redacted_content` is used for display in the UI. The audit engine analyzes the original content to detect violations, not the redacted version.

**Q15: Why store the original transcript if PII is redacted in messages?**
The violation detection engine needs the original content to match patterns accurately. If we ran pattern matching on already-redacted text, we'd miss violations in the original. The raw transcript is stored server-side only, not exposed in API responses. The API serves `redacted_content` for display. This is a deliberate design choice: analysis on originals, display of redacted versions.

## Testing

**Q16: What is the false positive rate for the deterministic rules?**
The deterministic rules use specific, targeted regex patterns with high precision. For the specific violation types tested (password disclosure, refund commitments, loan approvals, harmful language), false positive rates are very low (<5% estimated) because the patterns require specific agent-speaker attribution and specific syntactic structures. However, we explicitly do not claim zero false positives—hence the feedback loop (reviewer can mark CORRECT_DETECTION, FALSE_POSITIVE, etc.).

**Q17: How would you measure and improve detection accuracy over time?**
1. Reviewers label audit outcomes (FeedbackLabel enum)
2. Feedback is stored in `reviewer_feedback` with violation reference
3. Precision = TRUE_POSITIVE / (TRUE_POSITIVE + FALSE_POSITIVE) from feedback labels
4. Recall = TRUE_POSITIVE / (TRUE_POSITIVE + FALSE_NEGATIVE) from MISSED_VIOLATION labels
5. With sufficient feedback, detector versions can be tested in shadow mode against labeled data
6. Policy simulation feature allows testing modified detection configs against historical calls
7. Actual retraining or rule updates require authorization + creating a new policy version (I10)

**Q18: How does shadow auditing work?**
Shadow audit runs a new detector/policy version alongside the production version without changing production results. It logs comparison data: (call_id, production_result, shadow_result, agreement=True/False). The `detector_versions` concept allows this. Currently implemented conceptually; full shadow mode would require the worker to run both versions and compare, storing results in `policy_simulations` with `comparison_results` JSON. This lets teams validate new detection logic before promoting to production.

## Edge Cases

**Q19: What happens when the database is unavailable?**
Celery tasks will fail and be retried with exponential backoff (3 retries, 30-120s). After max retries, the task goes to the dead-letter queue. The API returns 503 for health/ready checks. I1 is preserved because on restart, the worker will find PENDING jobs and reprocess them. The system will catch up once the database is restored.

**Q20: How does the system handle very long transcripts?**
Maximum transcript size is 500KB (enforced in `CallIngestionRequest` validator). The NLP analysis iterates over messages linearly. The risk engine caps at 100 regardless of violation count. For extremely long transcripts (>1000 messages), the conversation-invariant check might have performance issues with the O(n²) contradiction search—this would require optimization (e.g., early termination, windowed analysis).

**Q21: What if the same call_id is submitted with a different transcript?**
The idempotency check uses SHA-256(call_id) as the key. If the call_id already exists, the system returns the existing call without updating the transcript. This is intentional: the first submission wins. This prevents replay attacks where an adversary re-submits a modified transcript after audit. If legitimate reprocessing is needed, an admin can trigger reprocessing which creates a new AuditJob for the existing call.

**Q22: How does the system handle calls with multiple violations of the same policy?**
The risk engine deduplicates by `policy_code`, keeping the highest confidence instance. However, all instances are stored as separate `Violation` records in the database with separate `EvidenceRecord` entries. This means the UI shows all evidence locations, but the risk score is not inflated by counting the same policy multiple times.

**Q23: What is the REQUIRES_REVIEW call status for?**
When an audit result has `violation_count > 0` (i.e., any violations detected), the call is marked `REQUIRES_REVIEW`. This distinguishes it from `COMPLETED` (no violations) and `FAILED` (processing error). The UI uses this to surface calls requiring human attention in the compliance analyst workflow.

**Q24: How does policy simulation work without corrupting production data?**
Policy simulations create draft configurations stored in `PolicySimulation.draft_config`. Running a simulation processes historical calls using the draft config (not the production config) and stores results in `comparison_results`. The production `violations` and `audit_results` tables are never modified. The simulation result includes: new_violations_found (would this policy catch more?), removed_violations (what does the current policy catch that the new one misses?), new_false_positives (reviewer-labeled FPs that the new policy still triggers).

**Q25: Describe a scenario where the system would correctly produce UNCERTAIN status.**
Scenario: An agent says "I promise no problem at all" (which matches POL-NLP-MISINFO-001 keyword "no problem at all" with confidence 0.70). No other violations are detected. Since 0.70 < 0.75 threshold, the finding is marked uncertain (`is_uncertain=True`). The risk engine, seeing only uncertain findings, sets `RiskScore.is_uncertain=True`. The AuditResult status is `UNCERTAIN`, the call status remains `REQUIRES_REVIEW`, and the UI shows "Requires human review - uncertain findings". A compliance analyst reviews the transcript and either confirms (labels CORRECT_DETECTION) or dismisses (labels FALSE_POSITIVE) the finding.
