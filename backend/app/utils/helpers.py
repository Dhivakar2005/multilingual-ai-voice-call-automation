import re
from datetime import datetime, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo


IST_TZ = ZoneInfo("Asia/Kolkata")


def normalize_phone(phone: Any) -> str:
    """Normalize Indian/international phone numbers to digits (last 10 digits for India if 12-digit 91...)."""
    if phone is None:
        return ""
    raw = str(phone).strip()
    # Handle float strings like "9876543210.0" from Excel/Sheets
    if raw.endswith(".0") and raw[:-2].isdigit():
        raw = raw[:-2]
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 12 and digits.startswith("91"):
        return digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        return digits[1:]
    return digits


def format_whatsapp_phone(phone: Any) -> str:
    """Format phone number for WhatsApp Cloud API (country code + number without +)."""
    digits = re.sub(r"\D", "", str(phone or ""))
    if digits.endswith("0") and "." in str(phone or ""):
        digits = re.sub(r"\D", "", str(phone).split(".")[0])
    if len(digits) == 10:
        return f"91{digits}"
    if len(digits) == 11 and digits.startswith("0"):
        return f"91{digits[1:]}"
    return digits


def parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    s = str(value).strip().lower()
    if s in {"1", "1.0", "true", "yes", "y", "available", "enabled"}:
        return True
    if s in {"0", "0.0", "false", "no", "n", "unavailable", "disabled", ""}:
        return False
    return default


def parse_float(value: Any, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    try:
        return float(str(value).replace(",", "").strip())
    except (ValueError, TypeError):
        return default


def parse_int(value: Any, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        return int(float(str(value).replace(",", "").strip()))
    except (ValueError, TypeError):
        return default


def parse_datetime_ist(value: Any, default_tz: Any = IST_TZ) -> Optional[datetime]:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=default_tz).astimezone(IST_TZ)
        return value.astimezone(IST_TZ)
    if not value:
        return None
    s = str(value).strip()
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=default_tz)
        return dt.astimezone(IST_TZ)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%d-%m-%Y %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=default_tz).astimezone(IST_TZ)
        except ValueError:
            continue
    return None


def normalize_order_status(raw_status: Any) -> str:
    """
    Map source statuses into the 3 canonical lifecycle states:
    1. Order Taken (includes 'Confirmed', 'New', 'Order Taken', etc.)
    2. Processing
    3. Completed
    """
    s = str(raw_status or "").strip().lower()
    if s in {"completed", "delivered", "done", "ready_completed"}:
        return "Completed"
    if s in {"processing", "preparing", "in_progress", "cooking", "dispatched"}:
        return "Processing"
    return "Order Taken"


def serialize_doc(doc: Any) -> Any:
    """Convert MongoDB ObjectId and datetime objects into JSON-serializable primitives."""
    if doc is None:
        return None
    if isinstance(doc, list):
        return [serialize_doc(item) for item in doc]
    if isinstance(doc, dict):
        out = {}
        for k, v in doc.items():
            if k == "_id":
                out["id"] = str(v)
            elif isinstance(v, datetime):
                out[k] = v.isoformat()
            elif isinstance(v, (dict, list)):
                out[k] = serialize_doc(v)
            else:
                out[k] = v
        return out
    return doc


_SUMMARY_STOPWORDS = {
    "the",
    "a",
    "an",
    "customer",
    "caller",
    "user",
    "agent",
    "someone",
    "unknown",
    "they",
    "he",
    "she",
}


def extract_customer_name_from_summary(summary: Any) -> str:
    """Extract customer name from AI call summary phrasings when user_name is blank."""
    if not summary:
        return ""
    text = str(summary).strip()
    patterns = [
        # "The customer, Divakar, ordered ..."
        r"\b(?:[Tt]he\s+)?(?:[Cc]ustomer|[Cc]aller)\s*,\s*([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z.]*)*)\s*,",
        # "Customer Gopalakrishnan placed ..." / "Customer Ramesh ordered ..."
        r"\b(?:[Cc]ustomer|[Cc]aller)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z.]*)*)\s+(?:placed|ordered|called|inquired|asked|wanted|confirmed|requested|provided|is|was)\b",
        # "Vijay C placed ..." / "Vishnu ordered ..."
        r"^([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z.]*)*)\s+(?:placed|ordered|called|inquired|asked|wanted|confirmed|requested)\b",
        # "... first for Dhivakar (...)"
        r"\bfirst\s+for\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z.]*)*)\b",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            candidate = m.group(1).strip()
            if candidate.lower() not in _SUMMARY_STOPWORDS:
                return candidate
    return ""


def extract_order_id_from_summary(summary: Any) -> str:
    """Extract DBH order ID (e.g., DBH-20261216-127) from AI call summary if present."""
    if not summary:
        return ""
    m = re.search(r"\b(DBH-\d{8}-\d+)\b", str(summary))
    return m.group(1) if m else ""
