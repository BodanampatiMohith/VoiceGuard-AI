from sqlalchemy import Column, String, Boolean, DateTime, Enum, Text, ForeignKey, Integer, Float, Index
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime, timezone
from app.database.base import Base
from app.database.types import GUID, JSONText
from app.models.enums import AlertStatus, AlertType, Severity


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    alert_type = Column(Enum(AlertType), nullable=False, index=True)
    severity = Column(Enum(Severity), nullable=False, index=True)
    status = Column(Enum(AlertStatus), nullable=False, default=AlertStatus.OPEN, index=True)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=False)
    call_id = Column(GUID(), ForeignKey("calls.id", ondelete="SET NULL"), nullable=True, index=True)
    audit_result_id = Column(GUID(), ForeignKey("audit_results.id", ondelete="SET NULL"), nullable=True)
    agent_id = Column(String(255), nullable=True, index=True)
    dedup_key = Column(String(255), nullable=True, unique=True, index=True)
    acknowledged_by = Column(String(255), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    assigned_to = Column(String(255), nullable=True)
    resolved_by = Column(String(255), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    metadata_ = Column("metadata", JSONText(), nullable=True, default=dict)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    notes = relationship("InvestigationNote", back_populates="alert", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_alerts_status_severity_created", "status", "severity", "created_at"),
    )


class InvestigationNote(Base):
    __tablename__ = "investigation_notes"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    alert_id = Column(GUID(), ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id = Column(GUID(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    alert = relationship("Alert", back_populates="notes")
    author = relationship("User", back_populates="investigation_notes")
