import hashlib
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from datetime import datetime, timezone
from typing import Optional
from app.database.base import get_db
from app.models.call import Call
from app.models.audit import AuditJob, AuditResult
from app.models.enums import CallStatus, AuditStatus
from app.security.dependencies import get_current_user, require_analyst_or_admin, require_any
from app.models.user import User
from app.schemas.call import (
    CallIngestionRequest, BulkCallIngestionRequest,
    CallResponse, CallStatusResponse, CallDetailResponse
)
import structlog

logger = structlog.get_logger()
router = APIRouter(prefix="/calls", tags=["Calls"])


def _make_idempotency_key(call_id: str) -> str:
    return hashlib.sha256(call_id.encode()).hexdigest()[:64]


async def _ingest_single_call(db: AsyncSession, body: CallIngestionRequest) -> tuple[Call, bool]:
    """
    Ingest a single call. Returns (call, is_new).
    I2: Duplicate call_id returns existing call without re-processing.
    """
    idem_key = _make_idempotency_key(body.call_id)

    # Check for existing call by idempotency key
    result = await db.execute(select(Call).where(Call.idempotency_key == idem_key))
    existing = result.scalar_one_or_none()
    if existing:
        return existing, False

    call = Call(
        call_id=body.call_id,
        agent_id=body.agent_id,
        customer_ref=body.customer_ref,
        call_timestamp=body.call_timestamp,
        duration_seconds=body.duration_seconds,
        language=body.language,
        source=body.source,
        raw_transcript=body.transcript,
        metadata_=body.metadata or {},
        idempotency_key=idem_key,
        payload_size_bytes=len(body.transcript.encode()),
        status=CallStatus.QUEUED,
    )
    db.add(call)
    await db.flush()

    # Create audit job
    job = AuditJob(
        call_id=call.id,
        status=AuditStatus.PENDING,
        audit_version="1.0",
        detector_version="1.0",
    )
    db.add(job)
    await db.flush()

    return call, True


@router.post("", response_model=CallResponse, status_code=status.HTTP_202_ACCEPTED)
async def ingest_call(
    body: CallIngestionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst_or_admin),
):
    call, is_new = await _ingest_single_call(db, body)
    await db.commit()

    if is_new:
        job_result = await db.execute(
            select(AuditJob).where(AuditJob.call_id == call.id, AuditJob.status == AuditStatus.PENDING)
        )
        job = job_result.scalar_one_or_none()
        if job:
            from app.config import settings
            if settings.use_celery:
                from app.workers.tasks import process_audit
                process_audit.apply_async(args=[str(job.id)], queue="audits")
                logger.info("call_queued", call_id=body.call_id, job_id=str(job.id))
            else:
                from app.services.audit_service import run_audit
                await run_audit(db, job)
                await db.commit()
                logger.info("call_audited_sync", call_id=body.call_id, job_id=str(job.id))

    return call


@router.post("/bulk", status_code=status.HTTP_202_ACCEPTED)
async def bulk_ingest_calls(
    body: BulkCallIngestionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst_or_admin),
):
    results = {"accepted": [], "duplicates": [], "errors": []}

    for call_req in body.calls:
        try:
            call, is_new = await _ingest_single_call(db, call_req)
            if is_new:
                results["accepted"].append(call_req.call_id)
            else:
                results["duplicates"].append(call_req.call_id)
        except Exception as e:
            results["errors"].append({"call_id": call_req.call_id, "error": str(e)})

    await db.commit()

    # Queue all new calls
    from app.config import settings
    for call_id in results["accepted"]:
        idem_key = _make_idempotency_key(call_id)
        call_result = await db.execute(select(Call).where(Call.idempotency_key == idem_key))
        call = call_result.scalar_one_or_none()
        if call:
            job_result = await db.execute(
                select(AuditJob).where(AuditJob.call_id == call.id, AuditJob.status == AuditStatus.PENDING)
            )
            job = job_result.scalar_one_or_none()
            if job:
                if settings.use_celery:
                    from app.workers.tasks import process_audit
                    process_audit.apply_async(args=[str(job.id)], queue="audits")
                else:
                    from app.services.audit_service import run_audit
                    await run_audit(db, job)
                    await db.commit()

    return {
        "total_submitted": len(body.calls),
        "accepted": len(results["accepted"]),
        "duplicates": len(results["duplicates"]),
        "errors": len(results["errors"]),
        "details": results,
    }


@router.get("", response_model=dict)
async def list_calls(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[CallStatus] = None,
    agent_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    query = select(Call)
    if status:
        query = query.where(Call.status == status)
    if agent_id:
        query = query.where(Call.agent_id == agent_id)

    total_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = total_result.scalar()

    query = query.order_by(Call.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    calls = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": str(c.id),
                "call_id": c.call_id,
                "agent_id": c.agent_id,
                "call_timestamp": c.call_timestamp.isoformat(),
                "status": c.status.value,
                "language": c.language,
                "duration_seconds": c.duration_seconds,
                "created_at": c.created_at.isoformat(),
            }
            for c in calls
        ],
    }


@router.get("/{call_id}/status")
async def get_call_status(
    call_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    result = await db.execute(select(Call).where(Call.call_id == call_id))
    call = result.scalar_one_or_none()
    if not call:
        raise HTTPException(status_code=404, detail="Call not found")

    # Get latest audit result with eager loading
    audit_result = None
    from sqlalchemy.orm import selectinload
    job_result = await db.execute(
        select(AuditJob)
        .options(selectinload(AuditJob.result))
        .where(AuditJob.call_id == call.id)
        .order_by(AuditJob.created_at.desc())
    )
    job = job_result.scalars().first()
    if job and job.result:
        audit_result = job.result

    return {
        "call_id": call.call_id,
        "status": call.status.value,
        "audit_status": audit_result.status.value if audit_result else None,
        "risk_score": audit_result.risk_score if audit_result else None,
        "risk_band": audit_result.risk_band.value if audit_result else None,
        "violation_count": audit_result.violation_count if audit_result else None,
    }


@router.get("/{call_id}", response_model=dict)
async def get_call_detail(
    call_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    from sqlalchemy.orm import selectinload
    result = await db.execute(
        select(Call)
        .options(selectinload(Call.messages))
        .where(Call.call_id == call_id)
    )
    call = result.scalar_one_or_none()
    if not call:
        raise HTTPException(status_code=404, detail="Call not found")

    # Get audit result
    from sqlalchemy.orm import selectinload
    from app.models.audit import Violation, EvidenceRecord
    job_result = await db.execute(
        select(AuditJob)
        .options(
            selectinload(AuditJob.result).selectinload(AuditResult.violations).selectinload(Violation.evidence_records),
            selectinload(AuditJob.result).selectinload(AuditResult.violations).selectinload(Violation.policy),
        )
        .where(AuditJob.call_id == call.id)
        .order_by(AuditJob.created_at.desc())
    )
    job = job_result.scalars().first()
    audit_data = None
    if job and job.result:
        r = job.result
        audit_data = {
            "id": str(r.id),
            "status": r.status.value,
            "risk_score": r.risk_score,
            "risk_band": r.risk_band.value,
            "has_critical_violation": r.has_critical_violation,
            "violation_count": r.violation_count,
            "is_uncertain": r.is_uncertain,
            "summary": r.summary,
            "score_breakdown": r.score_breakdown,
            "violations": [
                {
                    "id": str(v.id),
                    "policy_code": v.policy.policy_code if v.policy else None,
                    "policy_name": v.policy.name if v.policy else None,
                    "severity": v.severity.value,
                    "confidence": v.confidence,
                    "is_confirmed": v.is_confirmed,
                    "is_uncertain": v.is_uncertain,
                    "explanation": v.explanation,
                    "recommended_action": v.recommended_action,
                    "source_message_sequence": v.source_message_sequence,
                    "source_speaker": v.source_speaker,
                    "detection_method": v.detection_method.value,
                    "evidence": [
                        {
                            "sequence_number": e.sequence_number,
                            "speaker": e.speaker,
                            "exact_content": e.exact_content,
                            "matched_pattern": e.matched_pattern,
                            "context_before": e.context_before,
                            "context_after": e.context_after,
                        }
                        for e in v.evidence_records
                    ],
                }
                for v in r.violations
            ],
        }

    return {
        "id": str(call.id),
        "call_id": call.call_id,
        "agent_id": call.agent_id,
        "call_timestamp": call.call_timestamp.isoformat(),
        "status": call.status.value,
        "language": call.language,
        "duration_seconds": call.duration_seconds,
        "source": call.source,
        "messages": [
            {
                "id": str(m.id),
                "sequence_number": m.sequence_number,
                "speaker": m.speaker,
                "content": m.redacted_content or m.content,
                "has_pii": m.has_pii,
                "timestamp_offset_ms": m.timestamp_offset_ms,
            }
            for m in sorted(call.messages, key=lambda x: x.sequence_number)
        ],
        "audit_result": audit_data,
        "created_at": call.created_at.isoformat(),
    }
