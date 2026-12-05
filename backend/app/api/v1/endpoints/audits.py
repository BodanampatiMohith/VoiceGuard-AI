from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from typing import Optional
from app.database.base import get_db
from app.models.audit import AuditJob, AuditResult, Violation, EvidenceRecord, ReviewerFeedback
from app.models.call import Call
from app.models.enums import AuditStatus, RiskBand
from app.security.dependencies import get_current_user, require_analyst_or_admin, require_any
from app.models.user import User
from app.schemas.audit import FeedbackRequest

router = APIRouter(prefix="/audits", tags=["Audits"])


@router.get("")
async def list_audits(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[AuditStatus] = None,
    risk_band: Optional[RiskBand] = None,
    has_critical: Optional[bool] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    query = select(AuditResult)
    if status:
        query = query.where(AuditResult.status == status)
    if risk_band:
        query = query.where(AuditResult.risk_band == risk_band)
    if has_critical is not None:
        query = query.where(AuditResult.has_critical_violation == has_critical)

    total_q = await db.execute(select(func.count()).select_from(query.subquery()))
    total = total_q.scalar()

    query = query.order_by(AuditResult.created_at.desc()).offset((page-1)*page_size).limit(page_size)
    result = await db.execute(query)
    audits = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": str(a.id),
                "call_id": str(a.call_id),
                "status": a.status.value,
                "risk_score": a.risk_score,
                "risk_band": a.risk_band.value,
                "has_critical_violation": a.has_critical_violation,
                "violation_count": a.violation_count,
                "is_uncertain": a.is_uncertain,
                "summary": a.summary,
                "created_at": a.created_at.isoformat(),
            }
            for a in audits
        ],
    }


@router.get("/{audit_id}")
async def get_audit(
    audit_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    import uuid
    result = await db.execute(
        select(AuditResult)
        .options(
            selectinload(AuditResult.violations).selectinload(Violation.evidence_records),
            selectinload(AuditResult.violations).selectinload(Violation.policy),
            selectinload(AuditResult.feedback),
        )
        .where(AuditResult.id == uuid.UUID(audit_id))
    )
    audit = result.scalar_one_or_none()
    if not audit:
        raise HTTPException(status_code=404, detail="Audit not found")

    return {
        "id": str(audit.id),
        "job_id": str(audit.job_id),
        "call_id": str(audit.call_id),
        "status": audit.status.value,
        "risk_score": audit.risk_score,
        "risk_band": audit.risk_band.value,
        "has_critical_violation": audit.has_critical_violation,
        "violation_count": audit.violation_count,
        "is_uncertain": audit.is_uncertain,
        "summary": audit.summary,
        "score_breakdown": audit.score_breakdown,
        "scoring_version": audit.scoring_version,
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
            for v in audit.violations
        ],
        "feedback": [
            {
                "id": str(f.id),
                "label": f.label.value,
                "notes": f.notes,
                "created_at": f.created_at.isoformat(),
            }
            for f in audit.feedback
        ],
        "created_at": audit.created_at.isoformat(),
    }


@router.get("/{audit_id}/violations")
async def get_audit_violations(
    audit_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    import uuid
    result = await db.execute(
        select(Violation)
        .options(selectinload(Violation.evidence_records), selectinload(Violation.policy))
        .where(Violation.audit_result_id == uuid.UUID(audit_id))
    )
    violations = result.scalars().all()
    return [
        {
            "id": str(v.id),
            "policy_code": v.policy.policy_code if v.policy else None,
            "severity": v.severity.value,
            "confidence": v.confidence,
            "is_confirmed": v.is_confirmed,
            "explanation": v.explanation,
            "source_message_sequence": v.source_message_sequence,
            "evidence_count": len(v.evidence_records),
        }
        for v in violations
    ]


@router.post("/{audit_id}/reprocess")
async def reprocess_audit(
    audit_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst_or_admin),
):
    import uuid
    result = await db.execute(
        select(AuditResult).where(AuditResult.id == uuid.UUID(audit_id))
    )
    audit_result = result.scalar_one_or_none()
    if not audit_result:
        raise HTTPException(status_code=404, detail="Audit not found")

    # Create new audit job for reprocessing
    new_job = AuditJob(
        call_id=audit_result.call_id,
        status=AuditStatus.PENDING,
        audit_version="1.0",
        detector_version="1.0",
    )
    db.add(new_job)
    await db.commit()

    from app.workers.tasks import process_audit
    process_audit.apply_async(args=[str(new_job.id)], queue="audits")

    return {"message": "Reprocessing queued", "new_job_id": str(new_job.id)}


@router.post("/{audit_id}/feedback")
async def submit_feedback(
    audit_id: str,
    body: FeedbackRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst_or_admin),
):
    import uuid
    result = await db.execute(
        select(AuditResult).where(AuditResult.id == uuid.UUID(audit_id))
    )
    audit = result.scalar_one_or_none()
    if not audit:
        raise HTTPException(status_code=404, detail="Audit not found")

    violation_id = None
    if body.violation_id:
        try:
            violation_id = uuid.UUID(body.violation_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid violation_id")

    feedback = ReviewerFeedback(
        audit_result_id=audit.id,
        reviewer_id=current_user.id,
        label=body.label,
        notes=body.notes,
        violation_id=violation_id,
    )
    db.add(feedback)
    await db.commit()

    return {"message": "Feedback recorded", "feedback_id": str(feedback.id)}
