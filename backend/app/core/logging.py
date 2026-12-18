import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from zoneinfo import ZoneInfo

from app.core.config import get_settings

logger = logging.getLogger("dum_biryani_house")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


def now_ist() -> datetime:
    settings = get_settings()
    try:
        tz = ZoneInfo(settings.TIMEZONE)
    except Exception:
        tz = timezone.utc
    return datetime.now(tz)


def now_iso() -> str:
    return now_ist().isoformat()


async def record_execution_error(
    db: Any,
    *,
    source: str,
    failed_step: str,
    error_message: str,
    order_id: Optional[str] = None,
    phone: Optional[str] = None,
    execution_id: Optional[str] = None,
    status: str = "error",
    retryable: bool = False,
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    """Persist an operational or integration error into MongoDB execution_errors."""
    try:
        if db is None:
            return
        doc = {
            "timestamp": now_iso(),
            "timestamp_dt": datetime.now(timezone.utc),
            "source": source,
            "order_id": order_id or "",
            "phone": phone or "",
            "failed_step": failed_step,
            "error_message": str(error_message)[:1500],
            "execution_id": execution_id or "",
            "status": status,
            "retryable": retryable,
            "metadata": metadata or {},
        }
        await db.execution_errors.insert_one(doc)
    except Exception as exc:
        logger.warning("Failed to persist execution_error: %s", exc)


async def record_activity(
    db: Any,
    *,
    actor: str,
    action: str,
    entity_type: str,
    entity_id: str,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    try:
        if db is None:
            return
        await db.activity_logs.insert_one(
            {
                "timestamp": now_iso(),
                "timestamp_dt": datetime.now(timezone.utc),
                "actor": actor,
                "action": action,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "details": details or {},
            }
        )
    except Exception as exc:
        logger.warning("Failed to record activity: %s", exc)
