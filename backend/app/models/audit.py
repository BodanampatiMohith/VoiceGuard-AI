from sqlalchemy import Column, String, Boolean, DateTime, Enum, Text, ForeignKey, Integer, Float, UniqueConstraint, Index
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime, timezone
from app.database.base import Base
from app.database.types import GUID, JSONText
from app.models.enums import AuditStatus, Severity, DetectionMethod, RiskBand, FeedbackLabel


class AuditJob(Base):
    __tablename__ = "audit_jobs"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    call_id = Column(GUID(), ForeignKey("calls.id", ondelete="CASCADE"), nullable=False, index=True)
    celery_task_id = Column(String(255), nullable=True)
    status = Column(Enum(AuditStatus), nullable=False, default=AuditStatus.PENDING, index=True)
    audit_version = Column(String(50), nullable=False, default="1.0")
    detector_version = Column(String(50), nullable=False, default="1.0")
    policy_snapshot = Column(JSONText(), nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    processing_duration_ms = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    call = relationship("Call", back_populates="audit_jobs")
    result = relationship("AuditResult", back_populates="job", uselist=False, cascade="all, delete-orphan")


class AuditResult(Base):
    __tablename__ = "audit_results"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    job_id = Column(GUID(), ForeignKey("audit_jobs.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    call_id = Column(GUID(), ForeignKey("calls.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(Enum(AuditStatus), nullable=False)
    risk_score = Column(Float, nullable=False, default=0.0)
    risk_band = Column(Enum(RiskBand), nullable=False, default=RiskBand.SAFE)
    has_critical_violation = Column(Boolean, default=False, nullable=False, index=True)
    violation_count = Column(Integer, default=0)
    score_breakdown = Column(JSONText(), nullable=False, default=dict)
    summary = Column(Text, nullable=True)
    is_uncertain = Column(Boolean, default=False)
    scoring_version = Column(String(50), nullable=False, default="1.0")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    job = relationship("AuditJob", back_populates="result")
    violations = relationship("Violation", back_populates="audit_result", cascade="all, delete-orphan")
    feedback = relationship("ReviewerFeedback", back_populates="audit_result", cascade="all, delete-orphan")


class Violation(Base):
    __tablename__ = "violations"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    audit_result_id = Column(GUID(), ForeignKey("audit_results.id", ondelete="CASCADE"), nullable=False, index=True)
    policy_id = Column(GUID(), ForeignKey("policies.id", ondelete="RESTRICT"), nullable=False)
    policy_version = Column(Integer, nullable=False)
    detection_method = Column(Enum(DetectionMethod), nullable=False)
    severity = Column(Enum(Severity), nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    is_confirmed = Column(Boolean, default=False)
    is_uncertain = Column(Boolean, default=False)
    explanation = Column(Text, nullable=False)
    recommended_action = Column(String(500), nullable=True)
    source_message_sequence = Column(Integer, nullable=True)
    source_speaker = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    audit_result = relationship("AuditResult", back_populates="violations")
    policy = relationship("Policy", back_populates="violations")
    evidence_records = relationship("EvidenceRecord", back_populates="violation", cascade="all, delete-orphan")


class EvidenceRecord(Base):
    __tablename__ = "evidence_records"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    violation_id = Column(GUID(), ForeignKey("violations.id", ondelete="CASCADE"), nullable=False, index=True)
    source_message_id = Column(GUID(), ForeignKey("conversation_messages.id", ondelete="RESTRICT"), nullable=True)
    sequence_number = Column(Integer, nullable=False)
    speaker = Column(String(50), nullable=False)
    exact_content = Column(Text, nullable=False)
    matched_pattern = Column(String(500), nullable=True)
    context_before = Column(Text, nullable=True)
    context_after = Column(Text, nullable=True)
    timestamp_offset_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    violation = relationship("Violation", back_populates="evidence_records")


class ReviewerFeedback(Base):
    __tablename__ = "reviewer_feedback"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    audit_result_id = Column(GUID(), ForeignKey("audit_results.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_id = Column(GUID(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    label = Column(Enum(FeedbackLabel), nullable=False)
    notes = Column(Text, nullable=True)
    violation_id = Column(GUID(), ForeignKey("violations.id", ondelete="CASCADE"), nullable=True)
    feedback_version = Column(Integer, default=1)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    audit_result = relationship("AuditResult", back_populates="feedback")
    reviewer = relationship("User", back_populates="audit_actions", foreign_keys=[reviewer_id])
