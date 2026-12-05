from pydantic import BaseModel, ConfigDict
from typing import Optional, Any
from datetime import datetime
from uuid import UUID
from app.models.enums import AuditStatus, Severity, DetectionMethod, RiskBand, FeedbackLabel


class ViolationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    policy_id: UUID
    policy_code: Optional[str] = None
    policy_name: Optional[str] = None
    detection_method: DetectionMethod
    severity: Severity
    confidence: float
    is_confirmed: bool
    is_uncertain: bool
    explanation: str
    recommended_action: Optional[str] = None
    source_message_sequence: Optional[int] = None
    source_speaker: Optional[str] = None
    evidence: list[dict] = []
    created_at: datetime


class AuditResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    job_id: UUID
    call_id: UUID
    status: AuditStatus
    risk_score: float
    risk_band: RiskBand
    has_critical_violation: bool
    violation_count: int
    is_uncertain: bool
    summary: Optional[str] = None
    score_breakdown: dict
    scoring_version: str
    violations: list[ViolationResponse] = []
    created_at: datetime


class FeedbackRequest(BaseModel):
    label: FeedbackLabel
    notes: Optional[str] = None
    violation_id: Optional[str] = None


class ReprocessRequest(BaseModel):
    reason: Optional[str] = None
