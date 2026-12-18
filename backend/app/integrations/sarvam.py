from datetime import datetime, timedelta
from typing import Any, Dict, List
from zoneinfo import ZoneInfo
import httpx

from app.core.config import get_settings

IST = ZoneInfo("Asia/Kolkata")


class SarvamClient:
    """
    Client for Sarvam AI Voice Agent Analytics API (https://apps.sarvam.ai/api/analytics/v1/.../interactions).
    Requires a Workspace API key generated in apps.sarvam.ai -> Settings -> API Key (passed via X-API-Key),
    plus required start_datetime and end_datetime ISO 8601 query parameters.
    """

    def __init__(self) -> None:
        self.settings = get_settings()

    def is_configured(self) -> bool:
        return bool(self.settings.SARVAM_ANALYTICS_URL and self.settings.SARVAM_API_KEY)

    @staticmethod
    def _default_date_window(days: int = 30) -> Dict[str, str]:
        now = datetime.now(IST)
        start = (now - timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)
        return {
            "start_datetime": start.isoformat(),
            "end_datetime": now.isoformat(),
        }

    def _format_auth_error(self, status_code: int, body_text: str) -> str:
        if "Invalid API key format" in body_text:
            return (
                "HTTP 401: Invalid API key format. The Analytics API requires a Workspace API key "
                "from apps.sarvam.ai (Settings -> API Key), not an sk_... inference key."
            )
        return f"HTTP {status_code}: {body_text[:250]}"

    async def check_health(self) -> Dict[str, Any]:
        if not self.settings.SARVAM_ANALYTICS_URL:
            return {"status": "Not Configured", "message": "SARVAM_ANALYTICS_URL not set"}
        if not self.settings.SARVAM_API_KEY:
            return {
                "status": "Not Configured",
                "message": "SARVAM_API_KEY not configured (requires Workspace API key from apps.sarvam.ai)",
            }
        params = {**self._default_date_window(days=7), "limit": 1}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    self.settings.SARVAM_ANALYTICS_URL,
                    headers={"X-API-Key": self.settings.SARVAM_API_KEY.strip()},
                    params=params,
                )
            if resp.status_code == 200:
                return {"status": "Connected", "message": "Sarvam Analytics API reachable"}
            if resp.status_code in (401, 403):
                return {"status": "Error", "message": self._format_auth_error(resp.status_code, resp.text)}
            return {"status": "Error", "message": f"Sarvam returned HTTP {resp.status_code}: {resp.text[:200]}"}
        except Exception as exc:
            return {"status": "Disconnected", "message": f"Sarvam unreachable: {exc}"}

    async def fetch_interactions(self, limit: int = 100, days: int = 30) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "ok": False,
                "reason": "SARVAM_API_KEY is not configured",
                "interactions": [],
            }
        params = {
            **self._default_date_window(days=days),
            "include_transcript": "true",
            "limit": limit,
            "offset": 0,
        }
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.get(
                    self.settings.SARVAM_ANALYTICS_URL,
                    headers={"X-API-Key": self.settings.SARVAM_API_KEY.strip()},
                    params=params,
                )
            if resp.status_code != 200:
                reason = (
                    self._format_auth_error(resp.status_code, resp.text)
                    if resp.status_code in (401, 403)
                    else f"HTTP {resp.status_code}: {resp.text[:300]}"
                )
                return {"ok": False, "reason": reason, "interactions": []}
            data = resp.json()
            if isinstance(data, list):
                items: List[Dict[str, Any]] = data
            elif isinstance(data, dict):
                items = (
                    data.get("items")
                    or data.get("interactions")
                    or data.get("data")
                    or data.get("results")
                    or []
                )
            else:
                items = []
            return {"ok": True, "interactions": items}
        except Exception as exc:
            return {"ok": False, "reason": str(exc), "interactions": []}
