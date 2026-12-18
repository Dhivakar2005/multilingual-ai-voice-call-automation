from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_admin
from app.database.mongo import get_db
from app.integrations.google_sheets import GoogleSheetsClient
from app.integrations.sarvam import SarvamClient
from app.integrations.whatsapp import WhatsAppClient
from app.services.whatsapp_service import compute_whatsapp_stats, group_latest_whatsapp_logs
from app.utils.helpers import parse_datetime_ist, serialize_doc
from app.workers.scheduler import get_next_sync_time

router = APIRouter(prefix="/api", tags=["Dashboard & Analytics"])
IST = ZoneInfo("Asia/Kolkata")


def _to_ist_datetime(
    dt_val: Any, fallback_str: Any = None, fallback_default_tz: Any = IST
) -> Optional[datetime]:
    if isinstance(dt_val, datetime):
        if dt_val.tzinfo is None:
            dt_val = dt_val.replace(tzinfo=timezone.utc)
        return dt_val.astimezone(IST)
    return parse_datetime_ist(fallback_str, default_tz=fallback_default_tz)


def _compute_date_range(
    period: str, start_date: Optional[str], end_date: Optional[str]
) -> tuple[datetime, datetime]:
    now = datetime.now(IST)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "today":
        return today_start, now
    if period == "yesterday":
        y_start = today_start - timedelta(days=1)
        return y_start, today_start
    if period == "last_7_days":
        return today_start - timedelta(days=6), now
    if period == "last_30_days":
        return today_start - timedelta(days=29), now
    if period == "custom" and start_date:
        s_dt = parse_datetime_ist(start_date) or (today_start - timedelta(days=29))
        e_dt = parse_datetime_ist(end_date) if end_date else now
        if e_dt and e_dt.hour == 0 and e_dt.minute == 0:
            e_dt = e_dt.replace(hour=23, minute=59, second=59)
        return s_dt, e_dt or now
    # Default: all / last 30 days
    return today_start - timedelta(days=29), now


@router.get("/dashboard/summary")
async def get_dashboard_summary(
    period: str = Query("today", pattern="^(today|yesterday|last_7_days|last_30_days|all|custom)$"),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    if period == "all":
        order_filter: Dict[str, Any] = {}
        call_filter: Dict[str, Any] = {}
    else:
        s_dt, e_dt = _compute_date_range(period, start_date, end_date)
        s_utc = s_dt.astimezone(timezone.utc)
        e_utc = e_dt.astimezone(timezone.utc)
        order_filter = {"created_at_dt": {"$gte": s_utc, "$lte": e_utc}}
        call_filter = {"started_at_dt": {"$gte": s_utc, "$lte": e_utc}}

    orders = await db.orders.find(order_filter).sort("created_at_dt", -1).to_list(length=2000)
    all_orders_count = await db.orders.count_documents({})
    total_customers = await db.customers.count_documents({})
    calls = await db.voice_calls.find(call_filter).sort("started_at_dt", -1).to_list(length=2000)

    total_orders = len(orders)
    total_revenue = sum(float(o.get("total_amount", 0) or 0) for o in orders)
    status_counts = {"Order Taken": 0, "Processing": 0, "Completed": 0}
    for o in orders:
        st = o.get("status", "Order Taken")
        status_counts[st] = status_counts.get(st, 0) + 1

    # Voice call metrics (strictly from real records)
    total_calls = len(calls)
    successful_calls = sum(
        1 for c in calls if str(c.get("call_status", "")).lower() in {"completed", "success", "ended"}
    )
    failed_calls = sum(
        1 for c in calls if str(c.get("call_status", "")).lower() in {"failed", "error"}
    )
    durations = [float(c.get("duration_seconds", 0) or 0) for c in calls if c.get("duration_seconds")]
    avg_duration = round(sum(durations) / len(durations), 1) if durations else 0.0
    orders_from_calls = sum(1 for c in calls if c.get("related_order_id") or c.get("order_created"))
    conversion_rate = round((orders_from_calls / total_calls) * 100, 1) if total_calls else 0.0

    # Operations lists
    recent_orders = serialize_doc(orders[:6])
    awaiting_orders = serialize_doc([o for o in orders if o.get("status") == "Order Taken"][:6])
    completed_orders_list = serialize_doc([o for o in orders if o.get("status") == "Completed"][:6])
    latest_customers = serialize_doc(
        await db.customers.find({}).sort("synced_at", -1).limit(6).to_list(length=6)
    )
    raw_whatsapp_logs = (
        await db.whatsapp_logs.find({})
        .sort("timestamp_dt", -1)
        .to_list(length=5000)
    )
    canonical_whatsapp = group_latest_whatsapp_logs(raw_whatsapp_logs)
    wa_stats = compute_whatsapp_stats(raw_whatsapp_logs, canonical_whatsapp)
    latest_whatsapp = serialize_doc(canonical_whatsapp[:6])
    latest_errors = serialize_doc(
        await db.execution_errors.find({"dismissed_from_dashboard": {"$ne": True}})
        .sort("timestamp_dt", -1)
        .limit(6)
        .to_list(length=6)
    )

    # Sync summary
    sheets_cp = await db.sync_checkpoints.find_one({"source": "google_sheets"})
    sarvam_cp = await db.sync_checkpoints.find_one({"source": "sarvam_calls"})
    failed_syncs = await db.sync_logs.count_documents({"status": "failed"})
    pending_outbox = await db.sync_outbox.count_documents({"status": "pending"})

    is_stale = True
    if sheets_cp and sheets_cp.get("last_success_dt"):
        last_dt = sheets_cp["last_success_dt"]
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=timezone.utc)
        age_mins = (datetime.now(timezone.utc) - last_dt).total_seconds() / 60.0
        is_stale = age_mins > 45.0

    # Charts: orders & revenue per day, top selling items
    daily_map: Dict[str, Dict[str, Any]] = {}
    for o in orders:
        dt = _to_ist_datetime(o.get("created_at_dt"), o.get("created_at"), IST)
        day_key = dt.strftime("%Y-%m-%d") if dt else str(o.get("created_at", ""))[:10]
        if not day_key:
            continue
        if day_key not in daily_map:
            daily_map[day_key] = {"date": day_key, "orders": 0, "revenue": 0.0, "calls": 0}
        daily_map[day_key]["orders"] += 1
        daily_map[day_key]["revenue"] += float(o.get("total_amount", 0) or 0)

    for c in calls:
        dt = _to_ist_datetime(c.get("started_at_dt"), c.get("started_at"), timezone.utc)
        day_key = dt.strftime("%Y-%m-%d") if dt else str(c.get("started_at", ""))[:10]
        if not day_key:
            continue
        if day_key not in daily_map:
            daily_map[day_key] = {"date": day_key, "orders": 0, "revenue": 0.0, "calls": 0}
        daily_map[day_key]["calls"] += 1

    daily_series = sorted(daily_map.values(), key=lambda x: x["date"])

    # Peak hours distribution (24-hour IST breakdown from actual orders & calls)
    hourly_map: Dict[int, Dict[str, Any]] = {
        h: {
            "hour_num": h,
            "hour": f"{h:02d}:00",
            "label": datetime(2026, 1, 1, h, 0).strftime("%I %p").lstrip("0"),
            "orders": 0,
            "calls": 0,
            "revenue": 0.0,
        }
        for h in range(24)
    }
    has_peak_data = False
    for o in orders:
        dt = _to_ist_datetime(o.get("created_at_dt"), o.get("created_at"), IST)
        if dt is not None:
            h = dt.hour
            hourly_map[h]["orders"] += 1
            hourly_map[h]["revenue"] = round(
                hourly_map[h]["revenue"] + float(o.get("total_amount", 0) or 0), 2
            )
            has_peak_data = True

    for c in calls:
        dt = _to_ist_datetime(c.get("started_at_dt"), c.get("started_at"), timezone.utc)
        if dt is not None:
            h = dt.hour
            hourly_map[h]["calls"] += 1
            has_peak_data = True

    peak_hours = [hourly_map[h] for h in range(24)] if has_peak_data else []
    busiest_hour = (
        max(peak_hours, key=lambda x: (x["orders"], x["calls"], x["revenue"]))
        if peak_hours
        else None
    )

    # Top selling items from order_items
    order_ids = [o["order_id"] for o in orders if o.get("order_id")]
    top_items_pipeline = [
        {"$match": {"order_id": {"$in": order_ids}}} if order_ids else {"$match": {"order_id": "__none__"}},
        {
            "$group": {
                "_id": "$item_name",
                "quantity": {"$sum": "$quantity"},
                "revenue": {"$sum": "$subtotal"},
            }
        },
        {"$sort": {"quantity": -1}},
        {"$limit": 6},
    ]
    top_items_raw = await db.order_items.aggregate(top_items_pipeline).to_list(length=6)
    top_items = [
        {"item_name": r["_id"], "quantity": r["quantity"], "revenue": r["revenue"]}
        for r in top_items_raw
    ]

    # Integration health
    statuses = await db.integration_status.find({}).to_list(length=20)
    health_map = {s["name"]: serialize_doc(s) for s in statuses}

    # Alerts
    alerts: List[Dict[str, Any]] = []
    if status_counts.get("Order Taken", 0) > 0:
        alerts.append({
            "severity": "warning",
            "title": "Orders awaiting processing",
            "message": f"{status_counts['Order Taken']} order(s) are in 'Order Taken' state.",
        })
    if health_map.get("sarvam_ai", {}).get("status") in {"Not Configured", "Error", "Disconnected"}:
        alerts.append({
            "severity": "info",
            "title": "Sarvam AI voice analytics status",
            "message": health_map["sarvam_ai"].get("message", "Sarvam AI unavailable"),
        })
    if pending_outbox > 0:
        alerts.append({
            "severity": "warning",
            "title": "Pending Google Sheets writebacks",
            "message": f"{pending_outbox} dashboard update(s) queued in sync outbox.",
        })
    wa_failed = wa_stats.get("failed", 0)
    if wa_failed > 0:
        alerts.append({
            "severity": "error",
            "title": "WhatsApp delivery failures",
            "message": f"{wa_failed} WhatsApp notification(s) have unresolved failures.",
        })

    return {
        "period": period,
        "kpis": {
            "total_orders": total_orders,
            "all_time_orders": all_orders_count,
            "total_revenue": round(total_revenue, 2),
            "total_voice_calls": total_calls,
            "total_customers": total_customers,
            "awaiting_processing": status_counts.get("Order Taken", 0),
            "processing_orders": status_counts.get("Processing", 0),
            "completed_orders": status_counts.get("Completed", 0),
        },
        "order_status_distribution": [
            {"status": k, "count": v} for k, v in status_counts.items()
        ],
        "voice_overview": {
            "total_calls": total_calls,
            "successful_calls": successful_calls,
            "failed_calls": failed_calls,
            "missed_calls": None,  # Only shown when source provides missed call state
            "avg_duration_seconds": avg_duration,
            "orders_from_calls": orders_from_calls,
            "conversion_rate": conversion_rate,
        },
        "operations": {
            "recent_orders": recent_orders,
            "awaiting_orders": awaiting_orders,
            "completed_orders": completed_orders_list,
            "latest_customers": latest_customers,
            "latest_whatsapp": latest_whatsapp,
            "latest_errors": latest_errors,
        },
        "sync_summary": {
            "last_sheets_sync": sheets_cp.get("last_success_at") if sheets_cp else None,
            "last_voice_sync": sarvam_cp.get("last_success_at") if sarvam_cp else None,
            "next_scheduled_sync": get_next_sync_time(),
            "records_synchronized": sheets_cp.get("records_synced", 0) if sheets_cp else 0,
            "failed_sync_attempts": failed_syncs,
            "pending_outbox": pending_outbox,
            "is_stale": is_stale,
        },
        "charts": {
            "daily_series": daily_series,
            "top_selling_items": top_items,
            "peak_hours": peak_hours,
            "busiest_hour": busiest_hour,
        },
        "integration_health": health_map,
        "alerts": alerts,
    }


@router.get("/dashboard/health")
async def get_integration_health(
    live: bool = False,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    if live:
        wa = await WhatsAppClient().check_health()
        await db.integration_status.update_one(
            {"name": "whatsapp"}, {"$set": {**wa, "name": "whatsapp"}}, upsert=True
        )
        sarvam = await SarvamClient().check_health()
        await db.integration_status.update_one(
            {"name": "sarvam_ai"}, {"$set": {**sarvam, "name": "sarvam_ai"}}, upsert=True
        )
        sheets_mode = GoogleSheetsClient().get_auth_mode()
        await db.integration_status.update_one(
            {"name": "google_sheets"},
            {
                "$set": {
                    "name": "google_sheets",
                    "status": "Connected",
                    "message": f"Mode: {sheets_mode}",
                }
            },
            upsert=True,
        )
    statuses = await db.integration_status.find({}).to_list(length=20)
    return {"integrations": {s["name"]: serialize_doc(s) for s in statuses}}


@router.get("/analytics")
async def get_analytics(
    period: str = Query("last_30_days", pattern="^(today|yesterday|last_7_days|last_30_days|all|custom)$"),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    status: Optional[str] = None,
    order_type: Optional[str] = None,
    category: Optional[str] = None,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    query: Dict[str, Any] = {}
    if period != "all":
        s_dt, e_dt = _compute_date_range(period, start_date, end_date)
        query["created_at_dt"] = {
            "$gte": s_dt.astimezone(timezone.utc),
            "$lte": e_dt.astimezone(timezone.utc),
        }
    if status:
        query["status"] = status
    if order_type:
        query["order_type"] = order_type.lower()

    orders = await db.orders.find(query).sort("created_at_dt", 1).to_list(length=5000)
    order_ids = [o["order_id"] for o in orders]

    # Order type distribution
    type_counts: Dict[str, int] = {}
    status_counts: Dict[str, int] = {"Order Taken": 0, "Processing": 0, "Completed": 0}
    daily_map: Dict[str, Dict[str, Any]] = {}
    for o in orders:
        ot = o.get("order_type") or "unknown"
        type_counts[ot] = type_counts.get(ot, 0) + 1
        st = o.get("status") or "Order Taken"
        status_counts[st] = status_counts.get(st, 0) + 1
        dt = o.get("created_at_dt")
        day_key = dt.astimezone(IST).strftime("%Y-%m-%d") if isinstance(dt, datetime) else str(o.get("created_at", ""))[:10]
        if day_key:
            if day_key not in daily_map:
                daily_map[day_key] = {"date": day_key, "orders": 0, "revenue": 0.0}
            daily_map[day_key]["orders"] += 1
            daily_map[day_key]["revenue"] += float(o.get("total_amount", 0) or 0)

    # Items breakdown
    item_match: Dict[str, Any] = {"order_id": {"$in": order_ids}} if order_ids else {"order_id": "__none__"}
    items_agg = await db.order_items.aggregate([
        {"$match": item_match},
        {"$group": {"_id": "$item_name", "quantity": {"$sum": "$quantity"}, "revenue": {"$sum": "$subtotal"}}},
        {"$sort": {"quantity": -1}},
    ]).to_list(length=50)
    item_stats = [{"item_name": r["_id"], "quantity": r["quantity"], "revenue": r["revenue"]} for r in items_agg]

    # WhatsApp & Sync failure rates (computed from canonical latest message state)
    raw_wa_analytics = await db.whatsapp_logs.find({}).to_list(length=5000)
    wa_analytics_stats = compute_whatsapp_stats(raw_wa_analytics)
    total_wa = wa_analytics_stats.get("total", 0)
    failed_wa = wa_analytics_stats.get("failed", 0)
    total_syncs = await db.sync_logs.count_documents({})
    failed_syncs = await db.sync_logs.count_documents({"status": "failed"})
    n8n_errors = await db.execution_errors.count_documents({"source": "n8n_sheet"})

    calls = await db.voice_calls.find({}).to_list(length=2000)
    lang_counts: Dict[str, int] = {}
    for c in calls:
        lang = c.get("language") or "Unknown"
        lang_counts[lang] = lang_counts.get(lang, 0) + 1

    return {
        "restaurant_analytics": {
            "total_orders": len(orders),
            "total_revenue": round(sum(float(o.get("total_amount", 0) or 0) for o in orders), 2),
            "daily_trends": list(daily_map.values()),
            "top_selling_items": item_stats[:5],
            "least_selling_items": list(reversed(item_stats[-5:])) if len(item_stats) > 1 else [],
            "order_type_distribution": [{"name": k, "value": v} for k, v in type_counts.items()],
            "total_customers": await db.customers.count_documents({}),
        },
        "voice_analytics": {
            "total_calls": len(calls),
            "successful_calls": sum(1 for c in calls if str(c.get("call_status", "")).lower() in {"completed", "success", "ended"}),
            "failed_calls": sum(1 for c in calls if str(c.get("call_status", "")).lower() in {"failed", "error"}),
            "language_distribution": [{"language": k, "count": v} for k, v in lang_counts.items()],
        },
        "operational_analytics": {
            "orders_by_status": [{"status": k, "count": v} for k, v in status_counts.items()],
            "whatsapp_failure_rate": round((failed_wa / total_wa) * 100, 1) if total_wa else 0.0,
            "sync_failure_rate": round((failed_syncs / total_syncs) * 100, 1) if total_syncs else 0.0,
            "n8n_execution_errors": n8n_errors,
        },
    }
