from datetime import datetime, timezone
from typing import Optional
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import get_settings
from app.core.logging import logger
from app.database.mongo import db_manager
from app.sync.sync_service import SyncService

scheduler = AsyncIOScheduler(timezone="Asia/Kolkata")
SYNC_JOB_ID = "google_sheets_periodic_sync"


async def scheduled_sync_job() -> None:
    if db_manager.db is None:
        logger.warning("Skipping scheduled sync: MongoDB not connected")
        return
    settings_doc = await db_manager.db.restaurant_settings.find_one({"_id": "global"})
    if settings_doc and not settings_doc.get("auto_sync_enabled", True):
        logger.info("Scheduled sync skipped because auto_sync_enabled=False")
        return
    logger.info("Starting scheduled 30-minute Google Sheets + Sarvam sync")
    service = SyncService(db_manager.db)
    await service.run_full_sync(triggered_by="scheduler")


def start_scheduler(interval_minutes: Optional[int] = None) -> None:
    settings = get_settings()
    mins = interval_minutes or settings.SYNC_INTERVAL_MINUTES
    if scheduler.get_job(SYNC_JOB_ID):
        scheduler.remove_job(SYNC_JOB_ID)
    scheduler.add_job(
        scheduled_sync_job,
        trigger=IntervalTrigger(minutes=mins),
        id=SYNC_JOB_ID,
        replace_existing=True,
        max_instances=1,
    )
    if not scheduler.running:
        scheduler.start()
    logger.info("Sync scheduler active (every %d minutes)", mins)


def reschedule_sync(interval_minutes: int) -> None:
    if scheduler.get_job(SYNC_JOB_ID):
        scheduler.reschedule_job(
            SYNC_JOB_ID, trigger=IntervalTrigger(minutes=interval_minutes)
        )
    else:
        start_scheduler(interval_minutes)


def get_next_sync_time() -> Optional[str]:
    job = scheduler.get_job(SYNC_JOB_ID)
    if job and job.next_run_time:
        return job.next_run_time.isoformat()
    return None


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
