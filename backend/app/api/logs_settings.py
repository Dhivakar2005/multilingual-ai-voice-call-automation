from typing import Any, Dict, List, Optional
from bson import ObjectId
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import get_settings
from app.core.logging import now_iso, record_activity
from app.core.security import get_current_admin
from app.database.mongo import get_db
from app.integrations.google_sheets import GoogleSheetsClient
from app.integrations.sarvam import SarvamClient
from app.integrations.whatsapp import WhatsAppClient
from app.schemas.models import SettingsUpdateRequest
from app.utils.helpers import serialize_doc
from app.workers.scheduler import reschedule_sync

router = APIRouter(prefix="/api", tags=["Logs & Settings"])


@router.get("/logs")
async def list_execution_logs(
    search: Optional[str] = None,
    source: Optional[str] = None,
    status: Optional[str] = None,
    include_cleared: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    query: Dict[str, Any] = {}
    if not include_cleared:
        query["dismissed_from_dashboard"] = {"$ne": True}
    if search:
        q = search.strip()
        query["$or"] = [
            {"order_id": {"$regex": q, "$options": "i"}},
            {"phone": {"$regex": q, "$options": "i"}},
            {"failed_step": {"$regex": q, "$options": "i"}},
            {"error_message": {"$regex": q, "$options": "i"}},
            {"execution_id": {"$regex": q, "$options": "i"}},
        ]
    if source:
        query["source"] = source
    if status:
        query["status"] = status

    total = await db.execution_errors.count_documents(query)
    archived_total = await db.execution_errors.count_documents({"dismissed_from_dashboard": True})
    items = serialize_doc(
        await db.execution_errors.find(query)
        .sort("timestamp_dt", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
        .to_list(length=page_size)
    )
    return {
        "items": items,
        "total": total,
        "archived_total": archived_total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/logs/clear")
async def clear_dashboard_logs(
    payload: Optional[Dict[str, Any]] = Body(default=None),
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """
    Soft-clear execution logs from active dashboard views while keeping every
    record permanently stored in MongoDB (execution_errors).
    """
    log_ids: Optional[List[str]] = (payload or {}).get("log_ids") if payload else None
    filt: Dict[str, Any] = {"dismissed_from_dashboard": {"$ne": True}}
    if log_ids:
        oids = []
        for lid in log_ids:
            try:
                oids.append(ObjectId(lid))
            except Exception:
                oids.append(lid)
        filt["_id"] = {"$in": oids}

    update = {
        "$set": {
            "dismissed_from_dashboard": True,
            "dismissed_at": now_iso(),
            "dismissed_by": admin["username"],
        }
    }
    res = await db.execution_errors.update_many(filt, update)
    await record_activity(
        db,
        actor=admin["username"],
        action="clear_dashboard_logs",
        entity_type="execution_errors",
        entity_id="bulk" if not log_ids else ",".join(log_ids[:5]),
        details={"cleared_count": res.modified_count, "preserved_in_mongodb": True},
    )
    return {"cleared": res.modified_count, "stored_in_mongodb": True}


@router.post("/logs/{log_id}/clear")
async def clear_single_log(
    log_id: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    try:
        key: Any = ObjectId(log_id)
    except Exception:
        key = log_id
    res = await db.execution_errors.update_one(
        {"_id": key},
        {
            "$set": {
                "dismissed_from_dashboard": True,
                "dismissed_at": now_iso(),
                "dismissed_by": admin["username"],
            }
        },
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Log not found")
    return {"cleared": True, "stored_in_mongodb": True}


@router.post("/logs/{log_id}/restore")
async def restore_single_log(
    log_id: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    try:
        key: Any = ObjectId(log_id)
    except Exception:
        key = log_id
    res = await db.execution_errors.update_one(
        {"_id": key},
        {"$set": {"dismissed_from_dashboard": False, "restored_at": now_iso()}},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Log not found")
    return {"restored": True}


@router.get("/logs/{log_id}")
async def get_execution_log(
    log_id: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    try:
        oid = ObjectId(log_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid log ID") from exc
    doc = await db.execution_errors.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=404, detail="Log not found")
    return serialize_doc(doc)


@router.get("/settings")
async def get_restaurant_settings(
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    doc = await db.restaurant_settings.find_one({"_id": "global"})
    cfg = get_settings()
    return {
        "general": serialize_doc(doc) or {},
        "integrations_config": {
            "google_sheet_id": cfg.GOOGLE_SHEET_ID,
            "sheets_auth_mode": GoogleSheetsClient().get_auth_mode(),
            "whatsapp_configured": WhatsAppClient().is_configured(),
            "sarvam_configured": SarvamClient().is_configured(),
            "n8n_webhook_configured": bool(cfg.N8N_WEBHOOK_SECRET),
        },
    }


@router.patch("/settings")
async def update_restaurant_settings(
    payload: SettingsUpdateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    updates["updated_at"] = now_iso()
    await db.restaurant_settings.update_one(
        {"_id": "global"}, {"$set": updates}, upsert=True
    )
    if payload.sync_interval_minutes is not None:
        reschedule_sync(payload.sync_interval_minutes)
    await record_activity(
        db, actor=admin["username"], action="update_settings", entity_type="settings", entity_id="global"
    )
    doc = await db.restaurant_settings.find_one({"_id": "global"})
    return {"general": serialize_doc(doc)}


@router.get("/integrations/status")
async def get_integrations_status(
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    statuses = await db.integration_status.find({}).to_list(length=20)
    return {"items": serialize_doc(statuses)}
