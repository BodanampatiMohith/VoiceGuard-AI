from sqlalchemy import Column, String, Boolean, DateTime, Enum, Text, ForeignKey, Integer, UniqueConstraint, Index
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime, timezone
from app.database.base import Base
from app.database.types import GUID, JSONText
from app.models.enums import CallStatus


class Call(Base):
    __tablename__ = "calls"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    call_id = Column(String(255), unique=True, nullable=False, index=True)
    agent_id = Column(String(255), nullable=False, index=True)
    customer_ref = Column(String(255), nullable=True)
    call_timestamp = Column(DateTime(timezone=True), nullable=False)
    duration_seconds = Column(Integer, nullable=True)
    language = Column(String(10), default="en", nullable=False)
    source = Column(String(100), nullable=True)
    status = Column(Enum(CallStatus), nullable=False, default=CallStatus.RECEIVED, index=True)
    raw_transcript = Column(Text, nullable=False)
    metadata_ = Column("metadata", JSONText(), nullable=True, default=dict)
    idempotency_key = Column(String(255), unique=True, nullable=False, index=True)
    payload_size_bytes = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    messages = relationship("ConversationMessage", back_populates="call", cascade="all, delete-orphan", order_by="ConversationMessage.sequence_number")
    audit_jobs = relationship("AuditJob", back_populates="call", cascade="all, delete-orphan")


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    call_id = Column(GUID(), ForeignKey("calls.id", ondelete="CASCADE"), nullable=False)
    sequence_number = Column(Integer, nullable=False)
    speaker = Column(String(50), nullable=False)
    content = Column(Text, nullable=False)
    redacted_content = Column(Text, nullable=True)
    has_pii = Column(Boolean, default=False)
    timestamp_offset_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    call = relationship("Call", back_populates="messages")

    __table_args__ = (
        UniqueConstraint("call_id", "sequence_number", name="uq_message_call_seq"),
    )
