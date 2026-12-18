from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import get_settings
from app.core.logging import logger, now_iso, record_execution_error
from app.core.security import verify_n8n_secret
from app.database.mongo import get_db, update_integration_status
from app.schemas.models import N8nOrderWebhookPayload
from app.utils.helpers import (
    normalize_order_status,
    normalize_phone,
    parse_datetime_ist,
    parse_float,
    parse_int,
)

router = APIRouter(prefix="/api/webhooks", tags=["Webhooks"])


@router.post("/n8n", dependencies=[Depends(verify_n8n_secret)])
async def receive_n8n_order(
    payload: N8nOrderWebhookPayload,
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """
    Receives order-created events from the existing n8n workflow.
    Idempotent by order_id / request_id. Never overwrites dashboard-owned status changes.
    """
    order_id = (payload.order_id or "").strip()
    request_id = (payload.request_id or "").strip()
    if not order_id and not request_id:
        raise HTTPException(status_code=400, detail="Either order_id or request_id is required")

    if not order_id:
        order_id = request_id

    existing = await db.orders.find_one(
        {"$or": [{"order_id": order_id}, *([{"request_id": request_id}] if request_id else [])]}
    )
    phone = normalize_phone(payload.phone)
    created_dt = parse_datetime_ist(payload.created_at) or datetime.now(timezone.utc)
    created_str = payload.created_at or created_dt.isoformat()

    if existing and existing.get("status_owner") == "dashboard":
        effective_status = existing["status"]
        status_owner = "dashboard"
        status_history = existing.get("status_history", [])
        version = existing.get("version", 1)
    else:
        effective_status = normalize_order_status(payload.status)
        status_owner = "n8n_webhook"
        status_history = (
            existing.get("status_history", [])
            if existing
            else [
                {
                    "status": effective_status,
                    "raw_status": payload.status,
                    "changed_at": created_str,
                    "changed_by": "n8n_webhook",
                }
            ]
        )
        version = existing.get("version", 1) if existing else 1

    items_summary = (
        payload.items
        if isinstance(payload.items, str)
        else ", ".join(str(i) for i in payload.items) if isinstance(payload.items, list) else ""
    )

    order_doc = {
        "order_id": order_id,
        "request_id": request_id,
        "customer_name": payload.customer_name.strip(),
        "phone": phone,
        "order_type": payload.order_type.strip().lower(),
        "address": payload.address.strip(),
        "total_amount": payload.total_amount,
        "status": effective_status,
        "raw_sheet_status": payload.status,
        "status_owner": status_owner,
        "status_history": status_history,
        "version": version,
        "items_summary": items_summary,
        "created_at": created_str,
        "created_at_dt": created_dt,
        "extra_fields": payload.extra_fields,
        "source": "n8n_webhook",
        "synced_at": now_iso(),
    }

    res = await db.orders.update_one(
        {"order_id": order_id}, {"$set": order_doc}, upsert=True
    )

    # Upsert order_items if structured items provided
    if payload.order_items:
        for item in payload.order_items:
            iid = str(item.get("item_id", "")).strip()
            if not iid:
                continue
            await db.order_items.update_one(
                {"order_id": order_id, "item_id": iid},
                {
                    "$set": {
                        "order_id": order_id,
                        "item_id": iid,
                        "item_name": str(item.get("item_name", "")),
                        "quantity": parse_int(item.get("quantity"), 1),
                        "unit_price": parse_float(item.get("unit_price"), 0.0),
                        "subtotal": parse_float(item.get("subtotal"), 0.0),
                        "source": "n8n_webhook",
                        "synced_at": now_iso(),
                    }
                },
                upsert=True,
            )

    # Upsert customer by normalized phone
    if phone:
        cust_id = f"CUST-{phone}"
        await db.customers.update_one(
            {"customer_id": cust_id},
            {
                "$setOnInsert": {
                    "customer_id": cust_id,
                    "customer_name": payload.customer_name.strip(),
                    "phone": phone,
                    "address": payload.address.strip(),
                    "total_orders": 0,
                    "source": "n8n_webhook",
                },
                "$set": {"synced_at": now_iso()},
            },
            upsert=True,
        )

    # Capture voice call metadata if sent by n8n
    if payload.call_id:
        await db.voice_calls.update_one(
            {"call_id": payload.call_id},
            {
                "$set": {
                    "call_id": payload.call_id,
                    "phone": phone,
                    "customer_name": payload.customer_name.strip(),
                    "started_at": created_str,
                    "started_at_dt": created_dt,
                    "duration_seconds": payload.call_duration or 0.0,
                    "call_status": payload.call_status or "completed",
                    "language": payload.language or "",
                    "transcript": payload.transcript or "",
                    "ai_summary": payload.ai_summary or "",
                    "recording_url": payload.recording_url or "",
                    "related_order_id": order_id,
                    "order_created": True,
                    "source": "n8n_webhook",
                    "synced_at": now_iso(),
                }
            },
            upsert=True,
        )

    await update_integration_status(
        db,
        name="n8n",
        status="Connected",
        message=f"Last webhook received for order {order_id}",
    )

    return {
        "status": "ok",
        "order_id": order_id,
        "deduplicated": res.upserted_id is None,
    }


@router.get("/whatsapp")
async def verify_whatsapp_webhook(
    hub_mode: Optional[str] = Query(default=None, alias="hub.mode"),
    hub_verify_token: Optional[str] = Query(default=None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(default=None, alias="hub.challenge"),
):
    settings = get_settings()
    if hub_mode == "subscribe" and hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN:
        return PlainTextResponse(content=hub_challenge or "", status_code=200)
    raise HTTPException(status_code=403, detail="Verification token mismatch")


@router.post("/whatsapp")
async def receive_whatsapp_webhook(
    request: Request,
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    body: Dict[str, Any] = await request.json()
    updated = 0
    for entry in body.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for st in value.get("statuses", []):
                msg_id = st.get("id")
                status_val = st.get("status")  # sent, delivered, read, failed
                if msg_id and status_val:
                    status_lower = str(status_val).lower()
                    set_fields: Dict[str, Any] = {
                        "delivery_status": status_lower,
                        "webhook_updated_at": now_iso(),
                        "webhook_payload": st,
                    }
                    err_text = ""
                    if status_lower == "failed":
                        errs = st.get("errors") or []
                        if errs and isinstance(errs[0], dict):
                            err_text = errs[0].get("message") or errs[0].get("title") or "Delivery failed"
                        else:
                            err_text = "Delivery failed (webhook)"
                        set_fields["error_message"] = err_text

                    existing_log = await db.whatsapp_logs.find_one({"api_message_id": msg_id})
                    res = await db.whatsapp_logs.update_one(
                        {"api_message_id": msg_id},
                        {"$set": set_fields},
                    )
                    if res.modified_count:
                        updated += 1
                    if existing_log:
                        oid = existing_log.get("order_id") or ""
                        mtype = existing_log.get("message_type") or ""
                        if status_lower in {"sent", "delivered", "read"} and oid and mtype:
                            await db.execution_errors.update_many(
                                {
                                    "source": "whatsapp_api",
                                    "order_id": oid,
                                    "failed_step": f"send_{mtype}",
                                    "status": {"$ne": "resolved"},
                                },
                                {
                                    "$set": {
                                        "status": "resolved",
                                        "resolved_at": now_iso(),
                                        "resolved_by": "whatsapp_webhook",
                                        "dismissed_from_dashboard": True,
                                    }
                                },
                            )
                        elif status_lower == "failed" and oid and mtype:
                            await record_execution_error(
                                db,
                                source="whatsapp_api",
                                failed_step=f"send_{mtype}",
                                error_message=err_text,
                                order_id=oid,
                                phone=existing_log.get("customer_phone"),
                                retryable=True,
                            )
    logger.info("WhatsApp webhook processed, updated %d log(s)", updated)
    return {"status": "received", "updated": updated}
