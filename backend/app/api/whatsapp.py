from typing import Any, Dict, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_admin
from app.database.mongo import get_db
from app.schemas.models import WhatsAppSendRequest
from app.services.whatsapp_service import (
    SUCCESS_DELIVERY_STATUSES,
    WhatsAppService,
    compute_whatsapp_stats,
    group_latest_whatsapp_logs,
)
from app.utils.helpers import serialize_doc

router = APIRouter(prefix="/api/whatsapp", tags=["WhatsApp"])


@router.post("/send")
async def send_whatsapp_message(
    payload: WhatsAppSendRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    service = WhatsAppService(db)
    return await service.send_order_status_notification(
        order_id=payload.order_id,
        message_type=payload.message_type,
        admin_user=admin["username"],
        force_resend=payload.force_resend,
        custom_message=payload.custom_message,
    )


@router.get("/logs")
async def list_whatsapp_logs(
    order_id: Optional[str] = None,
    status: Optional[str] = None,
    message_type: Optional[str] = None,
    view: str = Query("latest", pattern="^(latest|all)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    all_raw = (
        await db.whatsapp_logs.find({})
        .sort("timestamp_dt", -1)
        .to_list(length=5000)
    )
    latest_logs = group_latest_whatsapp_logs(all_raw)
    stats = compute_whatsapp_stats(all_raw, latest_logs)

    source_items = latest_logs if view == "latest" else all_raw
    filtered: list[Dict[str, Any]] = []
    oid_q = order_id.strip().lower() if order_id else ""
    for item in source_items:
        if oid_q and oid_q not in str(item.get("order_id") or "").lower():
            continue
        if message_type and item.get("message_type") != message_type:
            continue
        if status:
            ds = str(item.get("delivery_status") or "").lower()
            if status == "successful":
                if ds not in SUCCESS_DELIVERY_STATUSES:
                    continue
            elif ds != status.lower():
                continue
        filtered.append(item)

    total = len(filtered)
    start = (page - 1) * page_size
    page_items = serialize_doc(filtered[start : start + page_size])
    return {
        "items": page_items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "view": view,
        "stats": stats,
    }


@router.get("/logs/{log_id}")
async def get_whatsapp_log(
    log_id: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    try:
        oid = ObjectId(log_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid log ID") from exc
    doc = await db.whatsapp_logs.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=404, detail="WhatsApp log not found")
    return serialize_doc(doc)
