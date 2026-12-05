from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel
from app.database.base import get_db
from app.models.policy import Policy, PolicyVersion
from app.models.enums import PolicyCategory, Severity
from app.security.dependencies import get_current_user, require_admin, require_any
from app.models.user import User

router = APIRouter(prefix="/policies", tags=["Policies"])


class PolicyCreateRequest(BaseModel):
    policy_code: str
    name: str
    description: str
    category: PolicyCategory
    severity: Severity
    detection_config: dict = {}
    effective_date: datetime


class PolicyUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    severity: Optional[Severity] = None
    detection_config: Optional[dict] = None
    change_summary: Optional[str] = None


@router.get("")
async def list_policies(
    category: Optional[PolicyCategory] = None,
    is_active: Optional[bool] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    query = select(Policy)
    if category:
        query = query.where(Policy.category == category)
    if is_active is not None:
        query = query.where(Policy.is_active == is_active)

    result = await db.execute(query.order_by(Policy.category, Policy.policy_code))
    policies = result.scalars().all()

    return [
        {
            "id": str(p.id),
            "policy_code": p.policy_code,
            "name": p.name,
            "description": p.description,
            "category": p.category.value,
            "severity": p.severity.value,
            "is_active": p.is_active,
            "current_version": p.current_version,
            "effective_date": p.effective_date.isoformat(),
            "created_at": p.created_at.isoformat(),
        }
        for p in policies
    ]


@router.post("", status_code=201)
async def create_policy(
    body: PolicyCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    existing = await db.execute(select(Policy).where(Policy.policy_code == body.policy_code))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail=f"Policy code {body.policy_code} already exists")

    policy = Policy(
        policy_code=body.policy_code,
        name=body.name,
        description=body.description,
        category=body.category,
        severity=body.severity,
        detection_config=body.detection_config,
        effective_date=body.effective_date,
        created_by=current_user.email,
        current_version=1,
    )
    db.add(policy)
    await db.flush()

    # Create initial version record (I10: policy modifications are versioned)
    version = PolicyVersion(
        policy_id=policy.id,
        version_number=1,
        name=body.name,
        description=body.description,
        category=body.category,
        severity=body.severity,
        detection_config=body.detection_config,
        change_summary="Initial version",
        created_by=current_user.email,
    )
    db.add(version)
    await db.commit()

    return {"id": str(policy.id), "policy_code": policy.policy_code, "version": 1}


@router.get("/{policy_id}")
async def get_policy(
    policy_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    import uuid
    result = await db.execute(
        select(Policy)
        .options(selectinload(Policy.versions))
        .where(Policy.id == uuid.UUID(policy_id))
    )
    policy = result.scalar_one_or_none()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")

    return {
        "id": str(policy.id),
        "policy_code": policy.policy_code,
        "name": policy.name,
        "description": policy.description,
        "category": policy.category.value,
        "severity": policy.severity.value,
        "detection_config": policy.detection_config,
        "is_active": policy.is_active,
        "current_version": policy.current_version,
        "effective_date": policy.effective_date.isoformat(),
        "created_by": policy.created_by,
        "updated_by": policy.updated_by,
        "versions": [
            {
                "version_number": v.version_number,
                "change_summary": v.change_summary,
                "created_by": v.created_by,
                "created_at": v.created_at.isoformat(),
            }
            for v in sorted(policy.versions, key=lambda x: x.version_number)
        ],
    }


@router.put("/{policy_id}")
async def update_policy(
    policy_id: str,
    body: PolicyUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    import uuid
    result = await db.execute(select(Policy).where(Policy.id == uuid.UUID(policy_id)))
    policy = result.scalar_one_or_none()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")

    # I10: Create new version record before updating
    new_version = policy.current_version + 1
    version = PolicyVersion(
        policy_id=policy.id,
        version_number=new_version,
        name=body.name or policy.name,
        description=policy.description,
        category=policy.category,
        severity=body.severity or policy.severity,
        detection_config=body.detection_config or policy.detection_config,
        change_summary=body.change_summary or "Updated",
        created_by=current_user.email,
    )
    db.add(version)

    if body.name:
        policy.name = body.name
    if body.severity:
        policy.severity = body.severity
    if body.detection_config is not None:
        policy.detection_config = body.detection_config
    policy.current_version = new_version
    policy.updated_by = current_user.email

    await db.commit()
    return {"id": str(policy.id), "version": new_version}


@router.patch("/{policy_id}/status")
async def toggle_policy_status(
    policy_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    import uuid
    result = await db.execute(select(Policy).where(Policy.id == uuid.UUID(policy_id)))
    policy = result.scalar_one_or_none()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")

    policy.is_active = not policy.is_active
    policy.updated_by = current_user.email
    await db.commit()

    return {"id": str(policy.id), "is_active": policy.is_active}
