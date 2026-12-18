from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_admin
from app.database.mongo import get_db
from app.integrations.sarvam import SarvamClient
from app.sync.sync_service import SyncService
from app.utils.helpers import (
    extract_customer_name_from_summary,
    extract_order_id_from_summary,
    serialize_doc,
)

router = APIRouter(prefix="/api/calls", tags=["Voice Calls"])

# Section 4: Backend-only fields excluded from dashboard responses
BACKEND_ONLY_CALL_FIELDS = {
    "raw_payload",
    "user_contact_hashed",
    "bot_contact_identifier",
    "campaign_id",
    "cohort_id",
    "job_id",
    "deployment_id",
    "app_version",
    "provider_identifier",
    "attempted_at",
}


def _sanitize_call(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not doc:
        return None
    clean = {k: v for k, v in doc.items() if k not in BACKEND_ONLY_CALL_FIELDS}
    if isinstance(clean.get("agent_variables"), dict):
        clean["agent_variables"] = {
            k: v
            for k, v in clean["agent_variables"].items()
            if not any(s in str(k).lower() for s in ("key", "token", "secret", "password"))
        }
    if not clean.get("customer_name") and clean.get("ai_summary"):
        extracted_name = extract_customer_name_from_summary(clean["ai_summary"])
        if extracted_name:
            clean["customer_name"] = extracted_name
    if not clean.get("related_order_id") and clean.get("ai_summary"):
        extracted_oid = extract_order_id_from_summary(clean["ai_summary"])
        if extracted_oid:
            clean["related_order_id"] = extracted_oid
            clean["order_created"] = True
    return serialize_doc(clean)


def _is_failed_call(c: Dict[str, Any]) -> bool:
    fr = str(c.get("failure_reason") or "").strip()
    if fr and fr != "NO_FAILURE_REASON":
        return True
    return str(c.get("call_status") or "").lower() in {"failed", "error"}


def _is_successful_call(c: Dict[str, Any]) -> bool:
    if _is_failed_call(c):
        return False
    goal = str(c.get("goal_overall_status") or "").lower()
    if goal in {"failed", "not_achieved"}:
        return False
    st = str(c.get("call_status") or "").lower()
    return st in {"completed", "success", "ended"} or goal in {
        "achieved",
        "success",
        "completed",
        "passed",
        "no_criteria",
        "",
    }


@router.get("")
async def list_calls(
    search: Optional[str] = None,
    status: Optional[str] = None,
    language: Optional[str] = None,
    direction: Optional[str] = None,
    call_scope: str = Query("all", pattern="^(all|live|debug)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    query: Dict[str, Any] = {}
    if search:
        q = search.strip()
        query["$or"] = [
            {"call_id": {"$regex": q, "$options": "i"}},
            {"customer_name": {"$regex": q, "$options": "i"}},
            {"phone": {"$regex": q, "$options": "i"}},
            {"related_order_id": {"$regex": q, "$options": "i"}},
        ]
    if status:
        query["call_status"] = status
    if language:
        query["language"] = language
    if direction:
        query["channel_direction"] = direction
    if call_scope == "live":
        query["is_debug_call"] = {"$ne": True}
    elif call_scope == "debug":
        query["is_debug_call"] = True

    total = await db.voice_calls.count_documents(query)
    raw_calls = (
        await db.voice_calls.find(query, {"raw_payload": 0})
        .sort("started_at_dt", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
        .to_list(length=page_size)
    )
    calls = [_sanitize_call(c) for c in raw_calls]

    all_calls = await db.voice_calls.find({}, {"raw_payload": 0}).to_list(length=2000)
    total_calls = len(all_calls)
    durations = [
        float(c.get("duration_seconds", 0) or 0)
        for c in all_calls
        if c.get("duration_seconds") is not None
    ]
    agent_latencies = [
        float(c.get("average_agent_response_time_in_seconds", 0) or 0)
        for c in all_calls
        if c.get("average_agent_response_time_in_seconds") is not None
    ]
    user_latencies = [
        float(c.get("average_user_response_time_in_seconds", 0) or 0)
        for c in all_calls
        if c.get("average_user_response_time_in_seconds") is not None
    ]
    msg_counts = [int(c.get("num_messages", 0) or 0) for c in all_calls]
    orders_created = sum(
        1 for c in all_calls if c.get("related_order_id") or c.get("order_created")
    )

    lang_dist: Dict[str, int] = {}
    dir_dist: Dict[str, int] = {}
    goal_dist: Dict[str, int] = {}
    channel_dist: Dict[str, int] = {}
    for c in all_calls:
        l = c.get("language") or "Unknown"
        lang_dist[l] = lang_dist.get(l, 0) + 1
        d = (c.get("channel_direction") or "unknown").capitalize()
        dir_dist[d] = dir_dist.get(d, 0) + 1
        g = c.get("goal_overall_status") or "unknown"
        goal_dist[g] = goal_dist.get(g, 0) + 1
        ch = f"{c.get('channel_type') or 'unknown'} / {c.get('channel_protocol') or 'unknown'}"
        channel_dist[ch] = channel_dist.get(ch, 0) + 1

    sarvam_health = await SarvamClient().check_health()

    return {
        "items": calls,
        "total": total,
        "page": page,
        "page_size": page_size,
        "sarvam_status": sarvam_health,
        "analytics": {
            "total_calls": total_calls,
            "successful_calls": sum(1 for c in all_calls if _is_successful_call(c)),
            "failed_calls": sum(1 for c in all_calls if _is_failed_call(c)),
            "avg_duration_seconds": round(sum(durations) / len(durations), 1) if durations else 0.0,
            "avg_agent_response_time_seconds": round(sum(agent_latencies) / len(agent_latencies), 2) if agent_latencies else 0.0,
            "avg_user_response_time_seconds": round(sum(user_latencies) / len(user_latencies), 2) if user_latencies else 0.0,
            "order_conversion_rate": round((orders_created / total_calls) * 100, 1) if total_calls else 0.0,
            "language_distribution": [{"language": k, "count": v} for k, v in lang_dist.items()],
            "direction_distribution": [{"direction": k, "count": v} for k, v in dir_dist.items()],
            "diagnostics": {
                "total_messages": sum(msg_counts),
                "avg_messages_per_call": round(sum(msg_counts) / total_calls, 1) if total_calls else 0.0,
                "log_issues_count": sum(1 for c in all_calls if c.get("has_log_issues")),
                "retried_calls_count": sum(
                    1
                    for c in all_calls
                    if int(c.get("retry_attempt", 1) or 1) > 1
                    or int(c.get("server_retry_attempt", 1) or 1) > 1
                ),
                "debug_calls_count": sum(1 for c in all_calls if c.get("is_debug_call")),
                "goal_status_distribution": [{"status": k, "count": v} for k, v in goal_dist.items()],
                "channel_breakdown": [{"channel": k, "count": v} for k, v in channel_dist.items()],
            },
        },
    }


@router.post("/sync")
async def sync_voice_calls(
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    return await SyncService(db).sync_sarvam_calls()


@router.get("/{call_id}")
async def get_call_detail(
    call_id: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    call = await db.voice_calls.find_one({"call_id": call_id}, {"raw_payload": 0})
    if not call:
        raise HTTPException(status_code=404, detail="Voice call not found")
    related_order = None
    if call.get("related_order_id"):
        related_order = await db.orders.find_one({"order_id": call["related_order_id"]})
    return {
        "call": _sanitize_call(call),
        "related_order": serialize_doc(related_order),
    }
