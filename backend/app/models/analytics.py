from sqlalchemy import Column, String, DateTime, Enum, Text, ForeignKey, Integer, Float, Index, Date
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime, timezone
from app.database.base import Base
from app.database.types import GUID, JSONText


class AgentMetric(Base):
    __tablename__ = "agent_metrics"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    agent_id = Column(String(255), nullable=False, index=True)
    metric_date = Column(Date, nullable=False)
    calls_audited = Column(Integer, default=0)
    violation_count = Column(Integer, default=0)
    critical_violation_count = Column(Integer, default=0)
    false_positive_count = Column(Integer, default=0)
    avg_risk_score = Column(Float, default=0.0)
    violation_categories = Column(JSONText(), default=dict)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        Index("ix_agent_metrics_agent_date", "agent_id", "metric_date", unique=True),
    )


class PolicySimulation(Base):
    __tablename__ = "policy_simulations"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    policy_id = Column(GUID(), ForeignKey("policies.id", ondelete="RESTRICT"), nullable=False)
    draft_config = Column(JSONText(), nullable=False)
    status = Column(String(50), nullable=False, default="PENDING")
    total_calls_tested = Column(Integer, default=0)
    new_violations_found = Column(Integer, default=0)
    removed_violations = Column(Integer, default=0)
    new_false_positives = Column(Integer, default=0)
    comparison_results = Column(JSONText(), nullable=True)
    created_by = Column(String(255), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class SystemEvent(Base):
    __tablename__ = "system_events"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    event_type = Column(String(100), nullable=False, index=True)
    severity = Column(String(20), nullable=False, default="INFO")
    message = Column(Text, nullable=False)
    metadata_ = Column("metadata", JSONText(), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)
