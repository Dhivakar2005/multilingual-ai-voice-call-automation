from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.logging import now_iso, record_activity
from app.core.security import get_current_admin
from app.database.mongo import get_db
from app.schemas.models import OrderStatusUpdateRequest
from app.services.whatsapp_service import WhatsAppService
from app.sync.sync_service import SyncService
from app.utils.helpers import parse_datetime_ist, serialize_doc

router = APIRouter(prefix="/api/orders", tags=["Orders"])


@router.get("")
async def list_orders(
    search: Optional[str] = None,
    status: Optional[str] = None,
    order_type: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    sort_by: str = Query("created_at_dt", pattern="^(created_at_dt|total_amount|order_id|status)$"),
    sort_dir: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    query: Dict[str, Any] = {}
    if search:
        q = search.strip()
        query["$or"] = [
            {"order_id": {"$regex": q, "$options": "i"}},
            {"customer_name": {"$regex": q, "$options": "i"}},
            {"phone": {"$regex": q, "$options": "i"}},
            {"request_id": {"$regex": q, "$options": "i"}},
        ]
    if status:
        query["status"] = status
    if order_type:
        query["order_type"] = order_type.lower()
    if start_date or end_date:
        dt_q: Dict[str, Any] = {}
        if start_date:
            s_dt = parse_datetime_ist(start_date)
            if s_dt:
                dt_q["$gte"] = s_dt.astimezone(timezone.utc)
        if end_date:
            e_dt = parse_datetime_ist(end_date)
            if e_dt:
                if e_dt.hour == 0 and e_dt.minute == 0:
                    e_dt = e_dt.replace(hour=23, minute=59, second=59)
                dt_q["$lte"] = e_dt.astimezone(timezone.utc)
        if dt_q:
            query["created_at_dt"] = dt_q

    total = await db.orders.count_documents(query)
    direction = 1 if sort_dir == "asc" else -1
    cursor = (
        db.orders.find(query)
        .sort(sort_by, direction)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    items = serialize_doc(await cursor.to_list(length=page_size))
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/{order_id}")
async def get_order_detail(
    order_id: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    order = await db.orders.find_one({"order_id": order_id})
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    items = await db.order_items.find({"order_id": order_id}).to_list(length=100)
    wa_logs = (
        await db.whatsapp_logs.find({"order_id": order_id})
        .sort("timestamp_dt", -1)
        .to_list(length=50)
    )
    voice_call = await db.voice_calls.find_one(
        {"$or": [{"related_order_id": order_id}, {"phone": order.get("phone")}]}
    )
    return {
        "order": serialize_doc(order),
        "items": serialize_doc(items),
        "whatsapp_history": serialize_doc(wa_logs),
        "related_voice_call": serialize_doc(voice_call),
    }


@router.patch("/{order_id}/status")
async def update_order_status(
    order_id: str,
    payload: OrderStatusUpdateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    order = await db.orders.find_one({"order_id": order_id})
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    current_version = int(order.get("version", 1))
    if payload.expected_version is not None and payload.expected_version != current_version:
        raise HTTPException(
            status_code=409,
            detail=f"Version conflict: expected {payload.expected_version}, current {current_version}",
        )

    new_status = payload.status
    history_entry = {
        "status": new_status,
        "previous_status": order.get("status"),
        "changed_at": now_iso(),
        "changed_by": admin["username"],
        "notes": payload.notes or "",
    }

    await db.orders.update_one(
        {"order_id": order_id, "version": current_version},
        {
            "$set": {
                "status": new_status,
                "status_owner": "dashboard",
                "updated_at": now_iso(),
                "updated_at_dt": datetime.now(timezone.utc),
            },
            "$inc": {"version": 1},
            "$push": {"status_history": history_entry},
        },
    )

    # Sync to Google Sheets (or queue in outbox if read-only/unavailable)
    sync_service = SyncService(db)
    sheets_res = await sync_service.write_or_queue_sheet_update(
        sheet_name="Orders",
        key_column="order_id",
        key_value=order_id,
        row_data={"status": new_status},
    )

    # Send WhatsApp notification (Processing or Completed) with duplicate protection
    wa_service = WhatsAppService(db)
    wa_res = await wa_service.send_order_status_notification(
        order_id=order_id,
        message_type=new_status,
        admin_user=admin["username"],
    )

    await record_activity(
        db,
        actor=admin["username"],
        action="update_order_status",
        entity_type="order",
        entity_id=order_id,
        details={"new_status": new_status, "sheets": sheets_res, "whatsapp": wa_res},
    )

    updated = await db.orders.find_one({"order_id": order_id})
    return {
        "order": serialize_doc(updated),
        "sheets_sync": sheets_res,
        "whatsapp_notification": wa_res,
    }
