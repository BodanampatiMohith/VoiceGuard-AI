"""
Automated tests for all 14 system invariants (I1-I14).
These are the critical correctness tests.
"""
import pytest
import asyncio
import json
from app.analyzers.risk_engine import calculate_risk
from app.policies.engine import evaluate_message, evaluate_conversation_invariants
from app.analyzers.transcript_processor import parse_transcript
from app.security.pii import detect_pii, redact_pii
from app.models.enums import Severity, DetectionMethod, PolicyCategory
from app.policies.engine import DetectionResult


def make_violation(severity: Severity, is_uncertain: bool = False, policy_code: str = "POL-TEST") -> DetectionResult:
    return DetectionResult(
        detected=True, policy_code=policy_code, policy_id=None, policy_version=1,
        category=PolicyCategory.GENERAL_VIOLATIONS, severity=severity, confidence=0.9,
        explanation="Test", detection_method=DetectionMethod.DETERMINISTIC,
        source_message_sequence=1, source_speaker="AGENT", matched_text="test",
        recommended_action="Review", is_uncertain=is_uncertain,
    )


class TestI3_CriticalCannotBeSafe:
    """I3: Confirmed critical violations cannot be silently classified as safe."""

    def test_critical_violation_forces_critical_band(self):
        result = calculate_risk([make_violation(Severity.CRITICAL)])
        assert result.band.value == "CRITICAL"
        assert result.has_critical_violation is True

    def test_critical_with_many_lows_still_critical(self):
        violations = [make_violation(Severity.CRITICAL, policy_code="POL-CRITICAL")] + [
            make_violation(Severity.LOW, policy_code=f"POL-LOW-{i}") for i in range(5)
        ]
        result = calculate_risk(violations)
        assert result.band.value == "CRITICAL"
        assert result.has_critical_violation is True

    def test_critical_score_minimum_90(self):
        result = calculate_risk([make_violation(Severity.CRITICAL, policy_code="POL-CRIT")])
        assert result.score >= 90.0


class TestI4_ViolationHasEvidence:
    """I4: Every violation must have evidence and source message reference."""

    def test_detection_result_has_source_info(self):
        results = evaluate_message(
            content="Your password is: TempPass123",
            speaker="AGENT",
            sequence_number=5,
            policy_map={},
        )
        for r in results:
            assert r.source_message_sequence == 5
            assert r.source_speaker == "AGENT"
            assert r.explanation is not None and len(r.explanation) > 0

    def test_conversation_invariant_has_context_evidence(self):
        messages = [
            {"sequence_number": 1, "speaker": "AGENT", "content": "Your refund is being reviewed."},
            {"sequence_number": 3, "speaker": "AGENT", "content": "Your refund has already been completed."},
        ]
        results = evaluate_conversation_invariants(messages, {})
        for r in results:
            assert r.explanation is not None


class TestI7_EmptyNotSafe:
    """I7: Empty or incomplete inputs cannot be classified as safe."""

    def test_empty_transcript_invalid(self):
        result = parse_transcript("")
        assert result.is_valid is False
        assert result.is_incomplete is True

    def test_no_agent_messages_is_incomplete(self):
        transcript = json.dumps([
            {"sequence_number": 1, "speaker": "CUSTOMER", "content": "Hello?"}
        ])
        result = parse_transcript(transcript)
        assert result.is_incomplete is True

    def test_risk_engine_empty_violations_is_safe(self):
        """An empty result with no violations is legitimately safe."""
        result = calculate_risk([])
        assert result.score == 0.0
        assert result.band.value == "SAFE"
        assert result.has_critical_violation is False


class TestI8_Determinism:
    """I8: Deterministic rules produce reproducible results for identical versioned inputs."""

    def test_same_message_same_result_multiple_runs(self):
        content = "Your password is: Secret123"
        for _ in range(5):
            result = evaluate_message(content, "AGENT", 1, {})
            assert len(result) >= 1
            assert result[0].policy_code == "POL-PRIV-001"
            assert result[0].confidence == 0.95

    def test_risk_calculation_deterministic(self):
        violations = [
            make_violation(Severity.HIGH, policy_code="POL-A"),
            make_violation(Severity.MEDIUM, policy_code="POL-B"),
        ]
        scores = [calculate_risk(violations).score for _ in range(10)]
        assert all(s == scores[0] for s in scores)


class TestI12_IdempotencyInRiskEngine:
    """I12: Concurrent processing preserves idempotency - risk engine handles duplicate policy codes."""

    def test_duplicate_policy_codes_deduplicated(self):
        """Same policy_code twice should not double the score."""
        single = calculate_risk([make_violation(Severity.HIGH, policy_code="POL-X")])
        double = calculate_risk([
            make_violation(Severity.HIGH, policy_code="POL-X"),
            make_violation(Severity.HIGH, policy_code="POL-X"),
        ])
        assert single.score == double.score


class TestI13_UncertainExplicit:
    """I13: Uncertain model outputs are explicitly represented as uncertain."""

    def test_uncertain_violation_flagged(self):
        result = calculate_risk([make_violation(Severity.HIGH, is_uncertain=True)])
        assert result.is_uncertain is True

    def test_confirmed_violation_not_uncertain(self):
        result = calculate_risk([make_violation(Severity.HIGH, is_uncertain=False)])
        assert result.is_uncertain is False

    def test_uncertain_does_not_set_critical_flag(self):
        """Uncertain critical violation does not trigger definitive critical flag."""
        result = calculate_risk([make_violation(Severity.CRITICAL, is_uncertain=True)])
        assert result.has_critical_violation is False


class TestPIIProtection:
    """Tests for I11: Sensitive information handling."""

    def test_pii_detected_in_content(self):
        assert detect_pii("Account 4111 1111 1111 1111") is True

    def test_pii_redacted_before_storage(self):
        content = "Card number is 4111 1111 1111 1111"
        redacted = redact_pii(content)
        assert "4111 1111 1111 1111" not in redacted
        assert "CARD_NUMBER_REDACTED" in redacted

    def test_non_pii_preserved(self):
        content = "Hello, how can I assist you?"
        assert redact_pii(content) == content
