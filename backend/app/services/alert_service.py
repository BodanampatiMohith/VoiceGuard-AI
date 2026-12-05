"""Alert generation and deduplication service."""
import hashlib
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.models.alert import Alert
from app.models.audit import AuditResult, Violation
from app.models.call import Call
from app.models.enums import AlertType, AlertStatus, Severity, RiskBand
import structlog

logger = structlog.get_logger()


def _make_dedup_key(alert_type: AlertType, call_id: str, policy_code: str = "") -> str:
    """Generate deduplication key to prevent duplicate alerts for same event."""
    raw = f"{alert_type.value}:{call_id}:{policy_code}"
    return hashlib.sha256(raw.encode()).hexdigest()[:64]


async def generate_alerts_for_audit(
    db: AsyncSession,
    audit_result: AuditResult,
    call: Call,
) -> list[Alert]:
    """
    Generate alerts based on audit result.
    Deduplication prevents duplicate alerts for same call/violation.
    """
    alerts = []

    if audit_result.has_critical_violation:
        # Critical violation alert
        violations = await db.execute(
            select(Violation).where(
                Violation.audit_result_id == audit_result.id,
                Violation.severity == Severity.CRITICAL,
            )
        )
        critical_violations = violations.scalars().all()

        for v in critical_violations:
            from app.models.policy import Policy
            policy = await db.get(Policy, v.policy_id)
            policy_code = policy.policy_code if policy else "UNKNOWN"

            dedup_key = _make_dedup_key(AlertType.CRITICAL_VIOLATION, str(call.id), policy_code)
            existing = await db.execute(
                select(Alert).where(Alert.dedup_key == dedup_key)
            )
            if existing.scalar_one_or_none():
                continue

            alert = Alert(
                alert_type=AlertType.CRITICAL_VIOLATION,
                severity=Severity.CRITICAL,
                status=AlertStatus.OPEN,
                title=f"Critical Violation: {policy_code} in call {call.call_id}",
                description=f"Critical policy violation detected in call {call.call_id} "
                            f"(Agent: {call.agent_id}). Policy: {policy_code}. "
                            f"{v.explanation}",
                call_id=call.id,
                audit_result_id=audit_result.id,
                agent_id=call.agent_id,
                dedup_key=dedup_key,
                metadata_={"policy_code": policy_code, "confidence": v.confidence},
            )
            db.add(alert)
            alerts.append(alert)

    elif audit_result.risk_band in (RiskBand.HIGH, RiskBand.CRITICAL):
        dedup_key = _make_dedup_key(AlertType.HIGH_RISK_CALL, str(call.id))
        existing = await db.execute(
            select(Alert).where(Alert.dedup_key == dedup_key)
        )
        if not existing.scalar_one_or_none():
            alert = Alert(
                alert_type=AlertType.HIGH_RISK_CALL,
                severity=Severity.HIGH,
                status=AlertStatus.OPEN,
                title=f"High Risk Call: {call.call_id} (Score: {audit_result.risk_score:.1f})",
                description=f"Call {call.call_id} from agent {call.agent_id} scored "
                            f"{audit_result.risk_score:.1f} ({audit_result.risk_band.value}). "
                            f"{audit_result.violation_count} violation(s) detected.",
                call_id=call.id,
                audit_result_id=audit_result.id,
                agent_id=call.agent_id,
                dedup_key=dedup_key,
                metadata_={"risk_score": audit_result.risk_score, "violation_count": audit_result.violation_count},
            )
            db.add(alert)
            alerts.append(alert)

    # Check for repeated violations by same agent
    if call.agent_id:
        recent_critical = await db.execute(
            select(func.count(Alert.id)).where(
                Alert.agent_id == call.agent_id,
                Alert.alert_type == AlertType.CRITICAL_VIOLATION,
                Alert.status != AlertStatus.CLOSED,
            )
        )
        critical_count = recent_critical.scalar() or 0

        if critical_count >= 3:
            dedup_key = _make_dedup_key(AlertType.REPEATED_VIOLATION, call.agent_id, "REPEAT")
            existing = await db.execute(
                select(Alert).where(Alert.dedup_key == dedup_key)
            )
            if not existing.scalar_one_or_none():
                alert = Alert(
                    alert_type=AlertType.REPEATED_VIOLATION,
                    severity=Severity.HIGH,
                    status=AlertStatus.OPEN,
                    title=f"Repeated Violations: Agent {call.agent_id}",
                    description=f"Agent {call.agent_id} has accumulated {critical_count} "
                                f"unresolved critical violation alerts. Requires management review.",
                    agent_id=call.agent_id,
                    dedup_key=dedup_key,
                    metadata_={"critical_count": critical_count},
                )
                db.add(alert)
                alerts.append(alert)

    await db.flush()
    logger.info("alerts_generated", call_id=str(call.call_id), count=len(alerts))
    return alerts
