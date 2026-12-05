from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel
from app.database.base import get_db
from app.models.alert import Alert, InvestigationNote
from app.models.enums import AlertStatus, AlertType, Severity
from app.security.dependencies import get_current_user, require_analyst_or_admin, require_any
from app.models.user import User

router = APIRouter(prefix="/alerts", tags=["Alerts"])


class NoteRequest(BaseModel):
    content: str


class ResolveRequest(BaseModel):
    resolution_notes: Optional[str] = None


@router.get("")
async def list_alerts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[AlertStatus] = None,
    alert_type: Optional[AlertType] = None,
    severity: Optional[Severity] = None,
    agent_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    query = select(Alert)
    if status:
        query = query.where(Alert.status == status)
    if alert_type:
        query = query.where(Alert.alert_type == alert_type)
    if severity:
        query = query.where(Alert.severity == severity)
    if agent_id:
        query = query.where(Alert.agent_id == agent_id)

    total_q = await db.execute(select(func.count()).select_from(query.subquery()))
    total = total_q.scalar()

    query = query.order_by(Alert.created_at.desc()).offset((page-1)*page_size).limit(page_size)
    result = await db.execute(query)
    alerts = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": str(a.id),
                "alert_type": a.alert_type.value,
                "severity": a.severity.value,
                "status": a.status.value,
                "title": a.title,
                "description": a.description,
                "call_id": str(a.call_id) if a.call_id else None,
                "agent_id": a.agent_id,
                "acknowledged_by": a.acknowledged_by,
                "created_at": a.created_at.isoformat(),
            }
            for a in alerts
        ],
    }


@router.get("/{alert_id}")
async def get_alert(
    alert_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    import uuid
    result = await db.execute(
        select(Alert)
        .options(selectinload(Alert.notes).selectinload(InvestigationNote.author))
        .where(Alert.id == uuid.UUID(alert_id))
    )
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    return {
        "id": str(alert.id),
        "alert_type": alert.alert_type.value,
        "severity": alert.severity.value,
        "status": alert.status.value,
        "title": alert.title,
        "description": alert.description,
        "call_id": str(alert.call_id) if alert.call_id else None,
        "agent_id": alert.agent_id,
        "acknowledged_by": alert.acknowledged_by,
        "acknowledged_at": alert.acknowledged_at.isoformat() if alert.acknowledged_at else None,
        "assigned_to": alert.assigned_to,
        "resolved_by": alert.resolved_by,
        "resolved_at": alert.resolved_at.isoformat() if alert.resolved_at else None,
        "metadata": alert.metadata_,
        "notes": [
            {
                "id": str(n.id),
                "content": n.content,
                "author": n.author.username if n.author else None,
                "created_at": n.created_at.isoformat(),
            }
            for n in alert.notes
        ],
        "created_at": alert.created_at.isoformat(),
    }


@router.post("/{alert_id}/acknowledge")
async def acknowledge_alert(
    alert_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst_or_admin),
):
    import uuid
    result = await db.execute(select(Alert).where(Alert.id == uuid.UUID(alert_id)))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    if alert.status != AlertStatus.OPEN:
        raise HTTPException(status_code=400, detail=f"Alert is already {alert.status.value}")

    alert.status = AlertStatus.ACKNOWLEDGED
    alert.acknowledged_by = current_user.username
    alert.acknowledged_at = datetime.now(timezone.utc)
    await db.commit()
    return {"message": "Alert acknowledged"}


@router.post("/{alert_id}/resolve")
async def resolve_alert(
    alert_id: str,
    body: ResolveRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst_or_admin),
):
    import uuid
    result = await db.execute(select(Alert).where(Alert.id == uuid.UUID(alert_id)))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.status = AlertStatus.RESOLVED
    alert.resolved_by = current_user.username
    alert.resolved_at = datetime.now(timezone.utc)

    if body.resolution_notes:
        note = InvestigationNote(
            alert_id=alert.id,
            author_id=current_user.id,
            content=f"[RESOLUTION] {body.resolution_notes}",
        )
        db.add(note)

    await db.commit()
    return {"message": "Alert resolved"}


@router.post("/{alert_id}/notes")
async def add_note(
    alert_id: str,
    body: NoteRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst_or_admin),
):
    import uuid
    result = await db.execute(select(Alert).where(Alert.id == uuid.UUID(alert_id)))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    if alert.status == AlertStatus.OPEN:
        alert.status = AlertStatus.INVESTIGATING
        alert.assigned_to = current_user.username

    note = InvestigationNote(
        alert_id=alert.id,
        author_id=current_user.id,
        content=body.content,
    )
    db.add(note)
    await db.commit()
    return {"message": "Note added", "note_id": str(note.id)}
