from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_admin
from app.database.mongo import get_db
from app.integrations.google_sheets import GoogleSheetsClient
from app.sync.sync_service import SyncService
from app.utils.helpers import serialize_doc
from app.workers.scheduler import get_next_sync_time

router = APIRouter(prefix="/api/sync", tags=["Synchronization"])


@router.post("")
async def trigger_manual_sync(
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    service = SyncService(db)
    result = await service.run_full_sync(triggered_by=f"manual:{admin['username']}")
    return serialize_doc(result)


@router.get("/status")
async def get_sync_status(
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    sheets_cp = await db.sync_checkpoints.find_one({"source": "google_sheets"})
    sarvam_cp = await db.sync_checkpoints.find_one({"source": "sarvam_calls"})
    pending_outbox = await db.sync_outbox.count_documents({"status": "pending"})
    failed_syncs = await db.sync_logs.count_documents({"status": "failed"})
    latest_log = await db.sync_logs.find_one({}, sort=[("started_at_dt", -1)])
    settings_doc = await db.restaurant_settings.find_one({"_id": "global"})
    return {
        "google_sheets_checkpoint": serialize_doc(sheets_cp),
        "sarvam_checkpoint": serialize_doc(sarvam_cp),
        "next_scheduled_sync": get_next_sync_time(),
        "sync_interval_minutes": (settings_doc or {}).get("sync_interval_minutes", 30),
        "auto_sync_enabled": (settings_doc or {}).get("auto_sync_enabled", True),
        "sheets_auth_mode": GoogleSheetsClient().get_auth_mode(),
        "pending_outbox_count": pending_outbox,
        "failed_sync_count": failed_syncs,
        "latest_sync": serialize_doc(latest_log),
    }


@router.get("/logs")
async def get_sync_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    total = await db.sync_logs.count_documents({})
    items = serialize_doc(
        await db.sync_logs.find({})
        .sort("started_at_dt", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
        .to_list(length=page_size)
    )
    outbox = serialize_doc(
        await db.sync_outbox.find({"status": "pending"}).limit(50).to_list(length=50)
    )
    return {"items": items, "total": total, "pending_outbox": outbox}


@router.post("/retry-outbox")
async def retry_outbox(
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    processed = await SyncService(db).process_outbox()
    return {"processed": processed}
