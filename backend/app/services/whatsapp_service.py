from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.logging import now_iso, record_execution_error
from app.integrations.whatsapp import WhatsAppClient
from app.utils.helpers import normalize_phone, parse_datetime_ist

SUCCESS_DELIVERY_STATUSES = {"accepted", "sent", "delivered", "read"}


def _log_sort_key(doc: Dict[str, Any]) -> Tuple[float, int]:
    dt = doc.get("timestamp_dt")
    if isinstance(dt, datetime):
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        ts_val = dt.timestamp()
    else:
        parsed = parse_datetime_ist(doc.get("timestamp"))
        ts_val = parsed.timestamp() if parsed else 0.0
    return (ts_val, int(doc.get("attempt_number") or 0))


def group_latest_whatsapp_logs(raw_logs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Collapse multiple retry attempts for the same (order_id, message_type) into one
    canonical entry reflecting its latest status. If a failed message was later sent
    successfully, its latest status is accepted/sent/delivered/read and it is no longer
    counted as a failure.
    """
    ordered = sorted(raw_logs, key=_log_sort_key, reverse=True)
    grouped: Dict[Tuple[str, ...], List[Dict[str, Any]]] = {}
    for doc in ordered:
        oid = str(doc.get("order_id") or "")
        mtype = str(doc.get("message_type") or "")
        if mtype == "Custom":
            key: Tuple[str, ...] = (
                oid,
                mtype,
                str(doc.get("_id") or doc.get("id") or doc.get("idempotency_key") or len(grouped)),
            )
        else:
            key = (oid, mtype)
        grouped.setdefault(key, []).append(doc)

    latest_items: List[Dict[str, Any]] = []
    for docs in grouped.values():
        canonical = dict(docs[0])
        canonical["total_attempts"] = len(docs)
        canonical["had_prior_failure"] = any(
            str(d.get("delivery_status", "")).lower() == "failed" for d in docs[1:]
        )
        latest_items.append(canonical)

    latest_items.sort(key=_log_sort_key, reverse=True)
    return latest_items


def compute_whatsapp_stats(
    raw_logs: List[Dict[str, Any]],
    latest_logs: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, int]:
    canonical = latest_logs if latest_logs is not None else group_latest_whatsapp_logs(raw_logs)
    unique_orders = {str(d.get("order_id") or "").strip() for d in canonical if d.get("order_id")}
    sent = sum(1 for d in canonical if d.get("delivery_status") in {"accepted", "sent"})
    delivered = sum(1 for d in canonical if d.get("delivery_status") == "delivered")
    read = sum(1 for d in canonical if d.get("delivery_status") == "read")
    failed = sum(1 for d in canonical if d.get("delivery_status") == "failed")
    pending = sum(1 for d in canonical if d.get("delivery_status") == "pending")
    return {
        "total_orders": len(unique_orders),
        "total": len(canonical),
        "total_attempts": len(raw_logs),
        "successful": sent + delivered + read,
        "sent": sent,
        "delivered": delivered,
        "read": read,
        "failed": failed,
        "pending": pending,
    }


class WhatsAppService:
    """
    Handles dashboard-owned WhatsApp notifications (Processing and Completed).
    Initial 'Order Taken' confirmation is owned by n8n and NEVER sent from here.
    Implements strict idempotency & duplicate protection.
    """

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.db = db
        self.client = WhatsAppClient()

    async def send_order_status_notification(
        self,
        *,
        order_id: str,
        message_type: str,
        admin_user: str,
        force_resend: bool = False,
        custom_message: Optional[str] = None,
    ) -> Dict[str, Any]:
        if message_type == "Order Taken":
            return {
                "sent": False,
                "blocked": True,
                "reason": "Initial Order Taken confirmation is owned by n8n workflow",
            }

        order = await self.db.orders.find_one({"order_id": order_id})
        if not order:
            return {"sent": False, "error": f"Order {order_id} not found"}

        # TODO: Restore dynamic customer phone for production once Meta business number is live
        # phone = normalize_phone(order.get("phone"))
        phone = "918610080257"
        customer_name = order.get("customer_name", "")

        # Check existing successful/accepted notification for this order_id + message_type
        existing_success = await self.db.whatsapp_logs.find_one(
            {
                "order_id": order_id,
                "message_type": message_type,
                "delivery_status": {"$in": ["accepted", "sent", "delivered", "read"]},
            }
        )
        if existing_success and not force_resend:
            return {
                "sent": False,
                "already_sent": True,
                "message": f"{message_type} notification already sent for order {order_id}",
                "existing_log_id": str(existing_success["_id"]),
            }

        # Count previous attempts for this order + message_type
        attempt_count = await self.db.whatsapp_logs.count_documents(
            {"order_id": order_id, "message_type": message_type}
        )
        attempt_number = attempt_count + 1
        idempotency_key = f"{order_id}:{message_type}:attempt:{attempt_number}"

        result = await self.client.send_order_notification(
            phone=phone,
            message_type=message_type,
            order_id=order_id,
            customer_name=customer_name,
            custom_message=custom_message,
        )

        delivery_status = "accepted" if result["success"] else "failed"
        await self.db.whatsapp_logs.update_many(
            {"order_id": order_id, "message_type": message_type, "is_latest": {"$ne": False}},
            {"$set": {"is_latest": False}},
        )

        log_doc = {
            "order_id": order_id,
            "customer_phone": phone,
            "message_type": message_type,
            "content": result.get("content", ""),
            "attempt_number": attempt_number,
            "idempotency_key": idempotency_key,
            "timestamp": now_iso(),
            "timestamp_dt": datetime.now(timezone.utc),
            "api_message_id": result.get("api_message_id"),
            "api_response": result.get("api_response", {}),
            "error_message": result.get("error", ""),
            "delivery_status": delivery_status,
            "sender": "dashboard_backend",
            "admin_user": admin_user,
            "is_resend": force_resend,
            "is_latest": True,
        }
        await self.db.whatsapp_logs.insert_one(log_doc)

        if result["success"]:
            resolved_ts = now_iso()
            await self.db.whatsapp_logs.update_many(
                {
                    "order_id": order_id,
                    "message_type": message_type,
                    "delivery_status": "failed",
                },
                {
                    "$set": {
                        "resolved_by_retry": True,
                        "resolved_at": resolved_ts,
                        "is_latest": False,
                    }
                },
            )
            await self.db.execution_errors.update_many(
                {
                    "source": "whatsapp_api",
                    "order_id": order_id,
                    "failed_step": f"send_{message_type}",
                    "status": {"$ne": "resolved"},
                },
                {
                    "$set": {
                        "status": "resolved",
                        "resolved_at": resolved_ts,
                        "resolved_by": admin_user,
                        "dismissed_from_dashboard": True,
                    }
                },
            )
        else:
            await record_execution_error(
                self.db,
                source="whatsapp_api",
                failed_step=f"send_{message_type}",
                error_message=result.get("error", "WhatsApp send failed"),
                order_id=order_id,
                phone=phone,
                retryable=True,
            )

        return {
            "sent": result["success"],
            "already_sent": False,
            "attempt_number": attempt_number,
            "idempotency_key": idempotency_key,
            "delivery_status": delivery_status,
            "api_message_id": result.get("api_message_id"),
            "error": result.get("error"),
        }
