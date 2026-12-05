from sqlalchemy import Column, String, Boolean, DateTime, Enum, Text, ForeignKey, Integer, UniqueConstraint, Index
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime, timezone
from app.database.base import Base
from app.database.types import GUID, JSONText
from app.models.enums import PolicyCategory, Severity


class Policy(Base):
    __tablename__ = "policies"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    policy_code = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(Enum(PolicyCategory), nullable=False, index=True)
    severity = Column(Enum(Severity), nullable=False)
    detection_config = Column(JSONText(), nullable=False, default=dict)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    effective_date = Column(DateTime(timezone=True), nullable=False)
    created_by = Column(String(255), nullable=False)
    updated_by = Column(String(255), nullable=True)
    current_version = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    versions = relationship("PolicyVersion", back_populates="policy", cascade="all, delete-orphan")
    violations = relationship("Violation", back_populates="policy")


class PolicyVersion(Base):
    __tablename__ = "policy_versions"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    policy_id = Column(GUID(), ForeignKey("policies.id", ondelete="CASCADE"), nullable=False)
    version_number = Column(Integer, nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(Enum(PolicyCategory), nullable=False)
    severity = Column(Enum(Severity), nullable=False)
    detection_config = Column(JSONText(), nullable=False, default=dict)
    change_summary = Column(Text, nullable=True)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    policy = relationship("Policy", back_populates="versions")

    __table_args__ = (
        UniqueConstraint("policy_id", "version_number", name="uq_policy_version"),
    )
