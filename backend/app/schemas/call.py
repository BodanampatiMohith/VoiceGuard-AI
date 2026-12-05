from pydantic import BaseModel, field_validator, model_validator, ConfigDict
from typing import Optional, Any
from datetime import datetime
from uuid import UUID
from app.models.enums import CallStatus
import hashlib


class CallIngestionRequest(BaseModel):
    call_id: str
    agent_id: str
    call_timestamp: datetime
    transcript: str
    customer_ref: Optional[str] = None
    duration_seconds: Optional[int] = None
    language: str = "en"
    source: Optional[str] = None
    metadata: Optional[dict] = None

    @field_validator("call_id")
    @classmethod
    def validate_call_id(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError("call_id cannot be empty")
        if len(v) > 255:
            raise ValueError("call_id too long")
        return v.strip()

    @field_validator("transcript")
    @classmethod
    def validate_transcript(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError("transcript cannot be empty")
        if len(v) > 500_000:
            raise ValueError("transcript exceeds 500KB limit")
        return v

    @field_validator("agent_id")
    @classmethod
    def validate_agent_id(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError("agent_id cannot be empty")
        return v.strip()


class BulkCallIngestionRequest(BaseModel):
    calls: list[CallIngestionRequest]

    @field_validator("calls")
    @classmethod
    def validate_calls(cls, v):
        if len(v) > 1000:
            raise ValueError("Bulk ingestion limited to 1000 calls per request")
        if len(v) == 0:
            raise ValueError("calls array cannot be empty")
        return v


class CallResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    call_id: str
    agent_id: str
    call_timestamp: datetime
    status: CallStatus
    language: str
    duration_seconds: Optional[int] = None
    created_at: datetime


class CallStatusResponse(BaseModel):
    call_id: str
    status: CallStatus
    audit_status: Optional[str] = None
    risk_score: Optional[float] = None
    risk_band: Optional[str] = None
    violation_count: Optional[int] = None


class CallDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    call_id: str
    agent_id: str
    call_timestamp: datetime
    status: CallStatus
    language: str
    duration_seconds: Optional[int] = None
    source: Optional[str] = None
    messages: list[dict] = []
    audit_result: Optional[dict] = None
    created_at: datetime
