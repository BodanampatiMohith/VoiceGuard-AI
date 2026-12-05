"""
Risk scoring engine - transparent, configurable, evidence-based.
Formula: R = min(100, sum(w_i × c_i × m_i))
Every score includes a full breakdown explaining each contribution.
"""
from dataclasses import dataclass, field
from typing import Optional
from app.config import settings
from app.models.enums import Severity, RiskBand
from app.policies.engine import DetectionResult

SEVERITY_WEIGHTS = {
    Severity.LOW: settings.RISK_WEIGHT_LOW,
    Severity.MEDIUM: settings.RISK_WEIGHT_MEDIUM,
    Severity.HIGH: settings.RISK_WEIGHT_HIGH,
    Severity.CRITICAL: settings.RISK_WEIGHT_CRITICAL,
}


@dataclass
class RiskContribution:
    policy_code: str
    severity: Severity
    weight: float
    confidence: float
    multiplier: float
    contribution: float
    explanation: str


@dataclass
class RiskScore:
    score: float
    band: RiskBand
    has_critical_violation: bool
    is_uncertain: bool
    contributions: list[RiskContribution]
    final_calculation: str
    scoring_version: str = "1.0"

    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "band": self.band.value,
            "has_critical_violation": self.has_critical_violation,
            "is_uncertain": self.is_uncertain,
            "scoring_version": self.scoring_version,
            "contributions": [
                {
                    "policy_code": c.policy_code,
                    "severity": c.severity.value,
                    "weight": c.weight,
                    "confidence": c.confidence,
                    "multiplier": c.multiplier,
                    "contribution": c.contribution,
                    "explanation": c.explanation,
                }
                for c in self.contributions
            ],
            "final_calculation": self.final_calculation,
        }


def _get_risk_band(score: float) -> RiskBand:
    if score <= settings.RISK_BAND_SAFE_MAX:
        return RiskBand.SAFE
    elif score <= settings.RISK_BAND_LOW_MAX:
        return RiskBand.LOW
    elif score <= settings.RISK_BAND_MEDIUM_MAX:
        return RiskBand.MEDIUM
    elif score <= settings.RISK_BAND_HIGH_MAX:
        return RiskBand.HIGH
    return RiskBand.CRITICAL


def calculate_risk(violations: list[DetectionResult]) -> RiskScore:
    """
    Calculate risk score from a list of detection results.
    - Confidence normalized to [0, 1]
    - No duplicate policy contributions (highest confidence wins per policy)
    - Confirmed critical violations always set critical flag
    - Uncertain-only violations render score uncertain
    """
    if not violations:
        return RiskScore(
            score=0.0,
            band=RiskBand.SAFE,
            has_critical_violation=False,
            is_uncertain=False,
            contributions=[],
            final_calculation="No violations detected. Score = 0.",
        )

    # Deduplicate: keep highest confidence per policy_code
    deduped: dict[str, DetectionResult] = {}
    for v in violations:
        if v.policy_code not in deduped or v.confidence > deduped[v.policy_code].confidence:
            deduped[v.policy_code] = v

    confirmed_violations = [v for v in deduped.values() if not v.is_uncertain]
    uncertain_violations = [v for v in deduped.values() if v.is_uncertain]

    has_critical = any(v.severity == Severity.CRITICAL for v in confirmed_violations)
    all_uncertain = len(confirmed_violations) == 0 and len(uncertain_violations) > 0

    contributions = []
    total_score = 0.0

    # Score confirmed violations at full weight
    for v in confirmed_violations:
        weight = SEVERITY_WEIGHTS.get(v.severity, settings.RISK_WEIGHT_MEDIUM)
        confidence = max(0.0, min(1.0, v.confidence))
        multiplier = 1.0  # configurable via policy config in future
        contribution = weight * confidence * multiplier
        total_score += contribution

        contributions.append(RiskContribution(
            policy_code=v.policy_code,
            severity=v.severity,
            weight=weight,
            confidence=confidence,
            multiplier=multiplier,
            contribution=round(contribution, 2),
            explanation=v.explanation,
        ))

    # Uncertain violations contribute at 50% weight
    for v in uncertain_violations:
        weight = SEVERITY_WEIGHTS.get(v.severity, settings.RISK_WEIGHT_MEDIUM)
        confidence = max(0.0, min(1.0, v.confidence)) * 0.5  # halved for uncertainty
        multiplier = 1.0
        contribution = weight * confidence * multiplier
        total_score += contribution

        contributions.append(RiskContribution(
            policy_code=v.policy_code,
            severity=v.severity,
            weight=weight,
            confidence=confidence,
            multiplier=multiplier,
            contribution=round(contribution, 2),
            explanation=f"[UNCERTAIN] {v.explanation}",
        ))

    # Critical override: confirmed critical violation forces CRITICAL band
    final_score = min(100.0, round(total_score, 2))
    band = _get_risk_band(final_score)

    if has_critical:
        band = RiskBand.CRITICAL
        if final_score < 90.0:
            final_score = 90.0

    calc_parts = [f"{c.policy_code}: {c.weight}×{c.confidence:.2f}×{c.multiplier}={c.contribution:.2f}" for c in contributions]
    final_calculation = f"R = min(100, {' + '.join([str(c.contribution) for c in contributions])}) = {final_score}"

    return RiskScore(
        score=final_score,
        band=band,
        has_critical_violation=has_critical,
        is_uncertain=all_uncertain,
        contributions=contributions,
        final_calculation=final_calculation,
    )
