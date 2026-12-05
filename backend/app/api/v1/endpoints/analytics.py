from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.base import get_db
from app.analytics.service import (
    get_overview, get_call_volume, get_violations_by_category,
    get_risk_distribution, get_agent_performance
)
from app.security.dependencies import require_any
from app.models.user import User

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview")
async def overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    return await get_overview(db)


@router.get("/call-volume")
async def call_volume(
    days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    return await get_call_volume(db, days)


@router.get("/violations")
async def violations_by_category(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    return await get_violations_by_category(db)


@router.get("/risk-distribution")
async def risk_distribution(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    return await get_risk_distribution(db)


@router.get("/agent-performance")
async def agent_performance(
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_any),
):
    return await get_agent_performance(db, limit)
