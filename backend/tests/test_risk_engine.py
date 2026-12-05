"""
Unit tests for the risk scoring engine.
Tests Invariants I3 (critical violations cannot be classified safe),
I8 (deterministic reproducibility), I13 (uncertain results explicitly represented).
"""
import pytest
from app.analyzers.risk_engine import calculate_risk, RiskScore
from app.models.enums import Severity, RiskBand, DetectionMethod, PolicyCategory
from app.policies.engine import DetectionResult


def make_detection(
    severity: Severity,
    confidence: float = 0.9,
    is_uncertain: bool = False,
    policy_code: str = "POL-TEST-001",
) -> DetectionResult:
    return DetectionResult(
        detected=True,
        policy_code=policy_code,
        policy_id=None,
        policy_version=1,
        category=PolicyCategory.GENERAL_VIOLATIONS,
        severity=severity,
        confidence=confidence,
        explanation="Test violation",
        detection_method=DetectionMethod.DETERMINISTIC,
        source_message_sequence=1,
        source_speaker="AGENT",
        matched_text="test",
        recommended_action="Review",
        is_uncertain=is_uncertain,
    )


class TestRiskEngineEmpty:
    def test_no_violations_returns_safe(self):
        result = calculate_risk([])
        assert result.score == 0.0
        assert result.band == RiskBand.SAFE
        assert result.has_critical_violation is False
        assert result.is_uncertain is False

    def test_no_violations_has_explanation(self):
        result = calculate_risk([])
        assert len(result.final_calculation) > 0


class TestRiskEngineSeverityWeights:
    def test_low_severity_produces_low_score(self):
        result = calculate_risk([make_detection(Severity.LOW, confidence=1.0)])
        assert result.score == 20.0
        assert result.band == RiskBand.LOW  # 20 > 19 → LOW band

    def test_critical_severity_forces_critical_band(self):
        """I3: Confirmed critical violation cannot be classified as safe."""
        result = calculate_risk([make_detection(Severity.CRITICAL, confidence=1.0)])
        assert result.band == RiskBand.CRITICAL
        assert result.has_critical_violation is True
        assert result.score >= 90.0

    def test_critical_low_confidence_still_critical(self):
        """I3: Even low confidence critical violation must trigger critical flag."""
        result = calculate_risk([make_detection(Severity.CRITICAL, confidence=0.3)])
        assert result.has_critical_violation is True
        assert result.band == RiskBand.CRITICAL


class TestRiskEngineDeduplication:
    def test_duplicate_policy_uses_highest_confidence(self):
        """Same policy_code should not contribute twice."""
        detections = [
            make_detection(Severity.HIGH, confidence=0.5, policy_code="POL-TEST-001"),
            make_detection(Severity.HIGH, confidence=0.9, policy_code="POL-TEST-001"),
        ]
        result = calculate_risk(detections)
        # Should only count once at 0.9 confidence
        single_result = calculate_risk([make_detection(Severity.HIGH, confidence=0.9, policy_code="POL-TEST-001")])
        assert result.score == single_result.score

    def test_different_policies_both_contribute(self):
        detections = [
            make_detection(Severity.LOW, confidence=1.0, policy_code="POL-A"),
            make_detection(Severity.LOW, confidence=1.0, policy_code="POL-B"),
        ]
        result = calculate_risk(detections)
        assert result.score == 40.0  # 20 + 20


class TestRiskEngineUncertainty:
    def test_uncertain_only_returns_uncertain_flag(self):
        """I13: Uncertain model outputs are explicitly represented."""
        result = calculate_risk([make_detection(Severity.HIGH, confidence=0.6, is_uncertain=True)])
        assert result.is_uncertain is True

    def test_uncertain_contributes_half_weight(self):
        """Uncertain violations contribute at 50% weight."""
        uncertain = calculate_risk([make_detection(Severity.HIGH, confidence=0.6, is_uncertain=True)])
        confirmed = calculate_risk([make_detection(Severity.HIGH, confidence=0.6, is_uncertain=False)])
        # Uncertain should be less (halved confidence)
        assert uncertain.score < confirmed.score

    def test_mix_of_confirmed_and_uncertain(self):
        detections = [
            make_detection(Severity.HIGH, confidence=0.9, is_uncertain=False, policy_code="POL-A"),
            make_detection(Severity.LOW, confidence=0.7, is_uncertain=True, policy_code="POL-B"),
        ]
        result = calculate_risk(detections)
        # Has confirmed violations → not uncertain
        assert result.is_uncertain is False


class TestRiskEngineDeterminism:
    def test_same_input_same_output(self):
        """I8: Deterministic rules produce reproducible results."""
        detections = [
            make_detection(Severity.HIGH, confidence=0.85, policy_code="POL-A"),
            make_detection(Severity.MEDIUM, confidence=0.70, policy_code="POL-B"),
        ]
        result1 = calculate_risk(detections)
        result2 = calculate_risk(detections)
        assert result1.score == result2.score
        assert result1.band == result2.band
        assert result1.has_critical_violation == result2.has_critical_violation


class TestRiskEngineScoreCap:
    def test_score_capped_at_100(self):
        """Score cannot exceed 100."""
        detections = [
            make_detection(Severity.CRITICAL, confidence=1.0, policy_code=f"POL-{i}")
            for i in range(10)
        ]
        result = calculate_risk(detections)
        assert result.score <= 100.0


class TestRiskEngineBands:
    def test_risk_bands_correct(self):
        cases = [
            (0.0, RiskBand.SAFE),
            (19.0, RiskBand.SAFE),
            (20.0, RiskBand.LOW),
            (39.0, RiskBand.LOW),
            (40.0, RiskBand.MEDIUM),
            (69.0, RiskBand.MEDIUM),
            (70.0, RiskBand.HIGH),
            (89.0, RiskBand.HIGH),
            (90.0, RiskBand.CRITICAL),
            (100.0, RiskBand.CRITICAL),
        ]
        from app.analyzers.risk_engine import _get_risk_band
        for score, expected_band in cases:
            assert _get_risk_band(score) == expected_band, f"Score {score} should be {expected_band}"
