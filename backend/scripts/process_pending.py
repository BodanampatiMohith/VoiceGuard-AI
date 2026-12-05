"""Process all pending audit jobs synchronously (local dev mode without Celery)."""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def process_pending():
    from app.database.base import AsyncSessionLocal
    from app.models.audit import AuditJob
    from app.models.enums import AuditStatus
    from app.services.audit_service import run_audit
    from sqlalchemy import select

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(AuditJob).where(AuditJob.status == AuditStatus.PENDING)
        )
        jobs = result.scalars().all()
        print(f"Found {len(jobs)} pending audit jobs")

        for job in jobs:
            try:
                await run_audit(db, job)
                await db.commit()
                print(f"  Processed job {job.id}")
            except Exception as e:
                await db.rollback()
                print(f"  Failed job {job.id}: {e}")

    print("Done processing pending jobs")


if __name__ == "__main__":
    asyncio.run(process_pending())
