"""
Celery tasks for background audit processing.
I2: Idempotency - duplicate delivery does not create duplicate audits.
I5: One failed job does not block unrelated jobs.
I12: Concurrent processing preserves idempotency.
"""
import asyncio
from celery import Task
from celery.utils.log import get_task_logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.workers.celery_app import celery_app
from app.database.base import AsyncSessionLocal
from app.models.audit import AuditJob, AuditResult
from app.models.call import Call
from app.models.enums import AuditStatus, CallStatus

logger = get_task_logger(__name__)


class DatabaseTask(Task):
    abstract = True

    def run_async(self, coro):
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()


@celery_app.task(
    bind=True,
    base=DatabaseTask,
    name="app.workers.tasks.process_audit",
    queue="audits",
    max_retries=3,
    default_retry_delay=30,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=120,
)
def process_audit(self, job_id: str) -> dict:
    """
    Process a single audit job.
    Idempotent: re-running for a completed job returns existing result.
    """
    logger.info(f"Processing audit job {job_id}")
    return self.run_async(_process_audit_async(job_id))


async def _process_audit_async(job_id: str) -> dict:
    from app.services.audit_service import run_audit
    from app.services.alert_service import generate_alerts_for_audit
    import uuid

    async with AsyncSessionLocal() as db:
        try:
            job = await db.get(AuditJob, uuid.UUID(job_id))
            if not job:
                logger.error(f"Job {job_id} not found")
                return {"status": "error", "error": "Job not found"}

            # I2: Idempotency - check if already completed
            if job.status == AuditStatus.COMPLETED:
                logger.info(f"Job {job_id} already completed, skipping")
                return {"status": "skipped", "reason": "already_completed"}

            # Check for existing result (concurrent delivery protection - I12)
            existing_result = await db.execute(
                select(AuditResult).where(AuditResult.job_id == job.id)
            )
            if existing_result.scalar_one_or_none():
                job.status = AuditStatus.COMPLETED
                await db.commit()
                return {"status": "skipped", "reason": "result_exists"}

            result = await run_audit(db, job)

            # Generate alerts
            call = await db.get(Call, job.call_id)
            if call and result.status != AuditStatus.FAILED:
                await generate_alerts_for_audit(db, result, call)

            await db.commit()

            return {
                "status": "completed",
                "job_id": job_id,
                "risk_score": result.risk_score,
                "risk_band": result.risk_band.value,
                "violation_count": result.violation_count,
            }

        except Exception as e:
            await db.rollback()
            logger.error(f"Audit task failed for job {job_id}: {e}")
            raise


@celery_app.task(
    bind=True,
    name="app.workers.tasks.generate_alerts",
    queue="alerts",
    max_retries=2,
    default_retry_delay=60,
)
def generate_alerts(self, audit_result_id: str) -> dict:
    """Standalone alert generation task."""
    return DatabaseTask().run_async(_generate_alerts_async(audit_result_id))


async def _generate_alerts_async(audit_result_id: str) -> dict:
    import uuid
    async with AsyncSessionLocal() as db:
        try:
            from app.services.alert_service import generate_alerts_for_audit
            audit_result = await db.get(AuditResult, uuid.UUID(audit_result_id))
            if not audit_result:
                return {"status": "error", "error": "Audit result not found"}

            call = await db.get(Call, audit_result.call_id)
            if not call:
                return {"status": "error", "error": "Call not found"}

            alerts = await generate_alerts_for_audit(db, audit_result, call)
            await db.commit()
            return {"status": "completed", "alerts_created": len(alerts)}
        except Exception as e:
            await db.rollback()
            raise
