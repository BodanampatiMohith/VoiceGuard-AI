"""Analytics service - all metrics computed from actual stored data."""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, case
from datetime import datetime, timezone, timedelta
from app.models.call import Call
from app.models.audit import AuditJob, AuditResult, Violation
from app.models.alert import Alert
from app.models.enums import CallStatus, AuditStatus, RiskBand, Severity, AlertStatus


async def get_overview(db: AsyncSession) -> dict:
    now = datetime.now(timezone.utc)
    today = now.date()

    # Total calls
    total_calls = (await db.execute(select(func.count(Call.id)))).scalar() or 0

    # Total audits
    total_audits = (await db.execute(select(func.count(AuditResult.id)))).scalar() or 0

    # Completed audits
    completed = (await db.execute(
        select(func.count(AuditResult.id)).where(AuditResult.status == AuditStatus.COMPLETED)
    )).scalar() or 0

    # Safe calls (no violations)
    safe_calls = (await db.execute(
        select(func.count(AuditResult.id)).where(AuditResult.violation_count == 0)
    )).scalar() or 0

    # Flagged calls (has violations)
    flagged_calls = (await db.execute(
        select(func.count(AuditResult.id)).where(AuditResult.violation_count > 0)
    )).scalar() or 0

    # Critical incidents
    critical_incidents = (await db.execute(
        select(func.count(AuditResult.id)).where(AuditResult.has_critical_violation == True)
    )).scalar() or 0

    # Pending audits
    pending = (await db.execute(
        select(func.count(AuditJob.id)).where(AuditJob.status.in_([AuditStatus.PENDING, AuditStatus.RUNNING]))
    )).scalar() or 0

    # Failed jobs
    failed = (await db.execute(
        select(func.count(AuditJob.id)).where(AuditJob.status == AuditStatus.FAILED)
    )).scalar() or 0

    # Average risk score
    avg_risk = (await db.execute(
        select(func.avg(AuditResult.risk_score)).where(AuditResult.status == AuditStatus.COMPLETED)
    )).scalar() or 0.0

    # Open alerts
    open_alerts = (await db.execute(
        select(func.count(Alert.id)).where(Alert.status == AlertStatus.OPEN)
    )).scalar() or 0

    audit_coverage = (completed / total_calls * 100) if total_calls > 0 else 0

    return {
        "total_calls": total_calls,
        "calls_audited": total_audits,
        "safe_calls": safe_calls,
        "flagged_calls": flagged_calls,
        "critical_incidents": critical_incidents,
        "pending_audits": pending,
        "failed_jobs": failed,
        "average_risk_score": round(float(avg_risk), 2),
        "audit_completion_rate": round(audit_coverage, 2),
        "open_alerts": open_alerts,
    }


async def get_call_volume(db: AsyncSession, days: int = 30) -> list:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    result = await db.execute(
        select(
            func.date(Call.created_at).label("date"),
            func.count(Call.id).label("total"),
            func.sum(case((Call.status == CallStatus.COMPLETED, 1), else_=0)).label("completed"),
        )
        .where(Call.created_at >= since)
        .group_by(func.date(Call.created_at))
        .order_by(func.date(Call.created_at))
    )
    rows = result.all()
    return [
        {
            "date": str(row.date),
            "total": row.total,
            "completed": row.completed or 0,
        }
        for row in rows
    ]


async def get_violations_by_category(db: AsyncSession) -> list:
    from app.models.policy import Policy
    result = await db.execute(
        select(
            Policy.category.label("category"),
            func.count(Violation.id).label("count"),
        )
        .join(Violation, Violation.policy_id == Policy.id)
        .group_by(Policy.category)
        .order_by(func.count(Violation.id).desc())
    )
    rows = result.all()
    return [{"category": row.category.value, "count": row.count} for row in rows]


async def get_risk_distribution(db: AsyncSession) -> dict:
    result = await db.execute(
        select(AuditResult.risk_band, func.count(AuditResult.id).label("count"))
        .group_by(AuditResult.risk_band)
    )
    rows = result.all()
    dist = {band.value: 0 for band in RiskBand}
    for row in rows:
        dist[row.risk_band.value] = row.count
    return dist


async def get_agent_performance(db: AsyncSession, limit: int = 20) -> list:
    result = await db.execute(
        select(
            Call.agent_id,
            func.count(Call.id).label("total_calls"),
            func.avg(AuditResult.risk_score).label("avg_risk"),
            func.sum(case((AuditResult.has_critical_violation == True, 1), else_=0)).label("critical_count"),
            func.sum(case((AuditResult.violation_count > 0, 1), else_=0)).label("flagged_count"),
        )
        .join(AuditResult, AuditResult.call_id == Call.id)
        .group_by(Call.agent_id)
        .order_by(func.avg(AuditResult.risk_score).desc())
        .limit(limit)
    )
    rows = result.all()
    return [
        {
            "agent_id": row.agent_id,
            "total_calls": row.total_calls,
            "avg_risk_score": round(float(row.avg_risk or 0), 2),
            "critical_violations": int(row.critical_count or 0),
            "flagged_calls": int(row.flagged_count or 0),
            "violation_rate": round((row.flagged_count or 0) / row.total_calls * 100, 2) if row.total_calls > 0 else 0,
        }
        for row in rows
    ]
